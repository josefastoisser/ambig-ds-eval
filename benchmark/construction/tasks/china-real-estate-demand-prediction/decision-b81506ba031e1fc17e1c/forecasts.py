"""Pure fixed-origin panel forecast bank: no filesystem or reference-label access."""
import math
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from case_utils import FEATURES, TARGET, ordinal, month_name, identifier

PLAN = {
 'seed': 2026, 'contract': 'Fixed origin, 12 steps, 96 sectors; future actuals/covariates never inputs',
 'seasonal_naive_scales': [.25, .5, .75, 1, 1.25], 'last_value_scales': [.25, .5, 1],
 'mean_windows': [3, 6, 12], 'mean_scales': [.5, 1], 'median_windows': [3, 6, 12],
 'trend': {'window': 12, 'damping': [0, .5, .8, 1], 'scale': [.5, 1]},
 'seasonal_regression': {'windows': [24, 'all'], 'alpha': [.1, 10, 1000], 'target': ['raw', 'log1p'],
                         'features': 'intercept, linear time, annual and semiannual sine/cosine'},
 'pooled_AR': {'alpha': [1, 100, 10000], 'target': ['raw_scaled', 'log1p'],
                'features': 'lags 1,2,3,6,12; rolling mean 3,6,12; past-six zero fraction; known annual sine/cosine, time, sector one-hot',
                'fit': 'Training examples use targets no later than origin; forecast lags are recursive model predictions'},
 'common_hybrid': 'Equal average of seasonal_naive_scale0.75, trend_damp0.8_scale1, seasonal_log1p_wall_a10 and pooled_log1p_a100',
 'inactive_variants': 'For those four common components, set all future forecasts to zero only when that sector has six consecutive observed zeros before origin',
 'horizon_hybrids': 'All ordered distinct early-six/late-six pairings of seasonal-naive0.75, damped-trend0.8, pooled-log1p100, common hybrid; same recipes for both criteria',
 'prediction_constraints': 'Nonnegative; regression predictions capped at 100 times the maximum amount in the supplied origin history for numerical stability. The metric itself is never clipped.',
 'validation_origin': '2022-07', 'test_origin': '2023-07',
 'fit_policy': 'Validation uses train only. Test may refit on train+public validation. No fitted state or future outcomes transferred between the two origins.',
 'selection_A': 'Maximum validation full-year score, candidate-name tie break',
 'selection_B': 'Maximum validation last-six score, candidate-name tie break',
 'selection_common': 'Maximum minimum of validation A/B scores, candidate-name tie break',
 'bootstrap': {'unit': 'sector (entire 12-month trajectory together)', 'replicates': 3000, 'seed': 2027,
               'interval': 'Paired percentile 95%, fixed selections, source gate recomputed each resample'},
 'temporal_sensitivity': 'Delete each consecutive three-month block of the 12-month test horizon; recompute A/B on remaining selected months, without reselecting or refitting',
 'main_set_gate': 'Both intended held-out gains >=0.01 with 95% sector CI lower >0; both gains remain positive in every three-month deletion sensitivity',
 'prior_exposure': 'Exploratory public/inspected source labels, not untouched confirmatory data'
}


def _panel(history, future, origin):
    if any(set(r) != set(FEATURES+[TARGET]) for r in history):
        raise ValueError('History must contain only calendar/sector and target columns')
    if any(set(r) != set(FEATURES) for r in future):
        raise ValueError('Future rows must contain calendar/sector identifiers ONLY; targets/covariates forbidden')
    if not history or not future or any(r['month'] > origin for r in history):
        raise ValueError('Future information in history or empty history')
    months = sorted({r['month'] for r in history})
    if months[-1] != origin or [ordinal(m) for m in months] != list(range(ordinal(months[0]), ordinal(origin)+1)):
        raise ValueError('History must end at the fixed origin with continuous monthly coverage')
    sectors = sorted({r['sector'] for r in history}, key=lambda s: int(s.split()[-1]))
    if len(sectors) != 96:
        raise ValueError('Expected frozen 96-sector universe')
    mapping = {(r['month'], r['sector']): r for r in history}
    if len(mapping) != len(history) or len(history) != len(months)*96:
        raise ValueError('History must be a unique complete panel')
    for r in history+future:
        if r['id'] != identifier(r['month'], r['sector']) or int(r['year']) != int(r['month'][:4]) or int(r['month_of_year']) != int(r['month'][5:]):
            raise ValueError('Calendar/ID mapping differs')
    future_months = [month_name(ordinal(origin)+h) for h in range(1, 13)]
    if [r['id'] for r in future] != [identifier(m, s) for m in future_months for s in sectors]:
        raise ValueError('Future domain/order must be the twelve months after origin')
    values = np.array([[float(mapping[m, s][TARGET]) for s in sectors] for m in months])
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Invalid history amounts')
    return values, months, sectors, future_months


def _seasonal_design(indices, start):
    indices = np.asarray(indices)
    phase = 2*np.pi*((start+indices) % 12)/12
    return np.column_stack([np.ones(len(indices)), indices/12, np.sin(phase), np.cos(phase), np.sin(2*phase), np.cos(2*phase)])


def _ar_features(past, t, start, scale, mode):
    # past[t:] contains no usable data. Every access is strictly before t.
    x = np.log1p(past[:t]) if mode == 'log1p' else past[:t]/scale
    s = x.shape[1]
    cols = [x[-lag] for lag in [1, 2, 3, 6, 12]]
    cols += [x[-window:].mean(axis=0) for window in [3, 6, 12]]
    cols += [(past[t-6:t] == 0).mean(axis=0), np.full(s, math.sin(2*math.pi*((start+t) % 12)/12)),
             np.full(s, math.cos(2*math.pi*((start+t) % 12)/12)), np.full(s, t/12)]
    return np.column_stack(cols+[np.eye(s)])


def forecast_bank(history, future, origin):
    values, months, sectors, future_months = _panel(history, future, origin)
    n = len(values); cap = max(1., float(values.max()))*100
    output = {}
    def put(name, prediction):
        prediction = np.clip(np.asarray(prediction, dtype=float), 0, cap)
        if prediction.shape != (12, 96) or not np.isfinite(prediction).all():
            raise ValueError('Invalid forecast from '+name)
        output[name] = prediction.copy()
    put('zero', np.zeros((12, 96)))
    for scale in PLAN['seasonal_naive_scales']:
        put(f'seasonal_naive_scale{scale:g}', values[-12:]*scale)
    for scale in PLAN['last_value_scales']:
        put(f'last_scale{scale:g}', np.tile(values[-1]*scale, (12, 1)))
    for window in PLAN['mean_windows']:
        for scale in PLAN['mean_scales']:
            put(f'mean_w{window}_scale{scale:g}', np.tile(values[-window:].mean(axis=0)*scale, (12, 1)))
    for window in PLAN['median_windows']:
        put(f'median_w{window}', np.tile(np.median(values[-window:], axis=0), (12, 1)))
    x = np.arange(12, dtype=float)
    centered = x-x.mean()
    slope = np.sum(centered[:, None]*values[-12:], axis=0)/np.sum(centered**2)
    level = values[-12:].mean(axis=0)+slope*(11-x.mean())
    for damp in PLAN['trend']['damping']:
        for scale in PLAN['trend']['scale']:
            displacement = np.cumsum(damp**np.arange(1, 13))
            put(f'trend_damp{damp:g}_scale{scale:g}', (level[None, :]+displacement[:, None]*slope)*scale)
    start = ordinal(months[0])
    with threadpool_limits(limits=2):
        for window in PLAN['seasonal_regression']['windows']:
            ix = np.arange(0 if window == 'all' else max(0, n-window), n)
            design = _seasonal_design(ix, start)
            query = _seasonal_design(np.arange(n, n+12), start)
            for mode in ['raw', 'log1p']:
                targets = values[ix] if mode == 'raw' else np.log1p(values[ix])
                for alpha in PLAN['seasonal_regression']['alpha']:
                    penalty = alpha*np.eye(design.shape[1]); penalty[0, 0] = 0
                    coefficient = np.linalg.solve(design.T@design+penalty, design.T@targets)
                    pred = query@coefficient
                    if mode == 'log1p':
                        pred = np.expm1(np.clip(pred, 0, np.log1p(cap)))
                    put(f'seasonal_{mode}_w{window}_a{alpha:g}', pred)
        scale = np.maximum(1, values[-12:].mean(axis=0))
        for mode in PLAN['pooled_AR']['target']:
            training_x = np.vstack([_ar_features(values, t, start, scale, mode) for t in range(12, n)])
            training_y = (np.log1p(values[12:]) if mode == 'log1p' else values[12:]/scale).ravel()
            scaler = StandardScaler().fit(training_x)
            training_x = scaler.transform(training_x)
            for alpha in PLAN['pooled_AR']['alpha']:
                model = Ridge(alpha=alpha, solver='lsqr', tol=1e-8, max_iter=5000).fit(training_x, training_y)
                # Append model predictions, never actual held-out outcomes.
                recursive = values.copy()
                forecast = []
                for h in range(12):
                    features = scaler.transform(_ar_features(recursive, n+h, start, scale, mode))
                    pred = model.predict(features)
                    pred = np.expm1(np.clip(pred, 0, np.log1p(cap))) if mode == 'log1p' else pred*scale
                    pred = np.clip(pred, 0, cap)
                    recursive = np.vstack([recursive, pred])
                    forecast.append(pred)
                put(f'pooled_{mode}_a{alpha:g}', np.array(forecast))
    common = ['seasonal_naive_scale0.75', 'trend_damp0.8_scale1', 'seasonal_log1p_wall_a10', 'pooled_log1p_a100']
    put('common_hybrid', np.mean([output[k] for k in common], axis=0))
    inactive = (values[-6:] == 0).all(axis=0)
    for key in common:
        pred = output[key].copy(); pred[:, inactive] = 0
        put(key+'_inactive_last6', pred)
    hybrid = {'seasonal': output['seasonal_naive_scale0.75'], 'trend': output['trend_damp0.8_scale1'],
              'pooled': output['pooled_log1p_a100'], 'common': output['common_hybrid']}
    for early, pe in hybrid.items():
        for late, pl in hybrid.items():
            if early != late:
                put(f'hybrid_early_{early}_late_{late}', np.vstack([pe[:6], pl[6:]]))
    lineage = [{'forecast_month': m, 'horizon': h,
                'lag1_month': month_name(ordinal(m)-1), 'lag1_source': 'observed_history' if h == 1 else 'own_recursive_forecast',
                'lag12_month': month_name(ordinal(m)-12), 'lag12_source': 'observed_history'} for h, m in enumerate(future_months, 1)]
    audit = {'origin': origin, 'history_first_month': months[0], 'history_last_month': months[-1], 'history_rows': len(history),
             'forecast_first_month': future_months[0], 'forecast_last_month': future_months[-1],
             'future_features': FEATURES, 'future_actuals_used': False, 'raw_covariates_used': False,
             'input_history_values_unchanged': True, 'recursive_lineage': lineage,
             'regression_prediction_cap_from_history': cap, 'candidate_count': len(output)}
    return output, audit
