"""Read real surveys separately from context and construct causal input features."""
import bisect
import collections
import csv
import hashlib
import io
import math
from datetime import datetime
from pathlib import Path
import zipfile

TARGETS = ['q_noise_nearby', 'q_noise_kind', 'q_earphones', 'q_thermal_preference']
DOMAINS = {
    'q_noise_nearby': ['A little', 'None', 'A lot'],
    'q_noise_kind': ['Not applicable', 'Talking', 'Traffic', 'Appliances', 'Other', 'Construction', 'Weather'],
    'q_earphones': ['No earphones', 'Not applicable', 'Earphones', 'Noise cancelling'],
    'q_thermal_preference': ['No change', 'Cooler', 'Warmer']}
SENSORS = ['ts_audio_exposure_environment', 'ts_heart_rate', 'ts_oxygen_saturation',
           'ts_resting_heart_rate', 'ts_stand_time', 'ts_step_count', 'ts_walking_distance']
TRAIN = '5_xesh_split_ipm_train.csv'
TEST = '5_xesh_split_ipm_test_public.csv'


def timestamp(text):
    return datetime.fromisoformat(text).timestamp()


def sha(file):
    h = hashlib.sha256()
    with Path(file).open('rb') as f:
        for block in iter(lambda: f.read(4*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def rows(z, name):
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig', newline=''))


def build_inputs(raw):
    sensors = collections.defaultdict(list)
    survey, original_test = [], []
    inventory, provenance = {}, []
    with zipfile.ZipFile(raw) as z:
        for name in [TRAIN, TEST]:
            patterns = collections.Counter()
            n = n_survey = 0
            for r in rows(z, name):
                n += 1
                present = sum(r[t] != '' for t in TARGETS)
                patterns[present] += 1
                assert present in [0,4], 'Partial labels require review'
                assert r['id_participant'] and r['time']
                if present:
                    assert name == TRAIN and r['ws_timestamp_start']
                    assert all(r[t] in DOMAINS[t] for t in TARGETS)
                    survey.append(r.copy())
                if r['ws_timestamp_start']:
                    n_survey += 1
                    if name == TEST:
                        original_test.append({k:v for k,v in r.items() if k not in TARGETS})
                t = timestamp(r['time'])
                for key in SENSORS:
                    if r[key] != '':
                        v = float(r[key])
                        assert math.isfinite(v)
                        sensors[(r['id_participant'], key)].append((t, v))
            inventory[name] = {'rows': n, 'survey_rows': n_survey,
                               'target_presence_count': dict(patterns), 'columns': list(r)}
        assert inventory[TRAIN]['rows'] == 430306
        assert len(survey) == 1680 and inventory[TRAIN]['survey_rows'] == 1680
        assert len(original_test) == 624 and inventory[TEST]['rows'] == 162056
        for records in sensors.values():
            records.sort()
        weather = {}
        for name in sorted(z.namelist()):
            if not name.startswith('3_weather_'):
                continue
            if name == '3_weather_stations.csv':
                rs = list(rows(z,name))
                inventory[name] = {'rows': len(rs), 'columns': list(rs[0]), 'role': 'station metadata; no targets'}
                continue
            key = name.removeprefix('3_weather_').removesuffix('_processed.csv').replace('-','_')
            series = collections.defaultdict(list)
            n = 0
            for r in rows(z,name):
                n += 1
                ts = timestamp(r[''])
                values = [float(v) for k,v in r.items() if k and v != '']
                assert all(math.isfinite(v) for v in values)
                if values:
                    if key == 'wind_direction':
                        for component, fn in [('sin',math.sin),('cos',math.cos)]:
                            series[key+'_'+component].append((ts, math.fsum(fn(math.radians(v)) for v in values)/len(values)))
                    else:
                        series[key].append((ts, math.fsum(values)/len(values)))
            for k, values in series.items():
                weather[k] = sorted(values)
            inventory[name] = {'rows': n, 'columns': list(r), 'role': 'exogenous weather; no targets'}
        member_hashes = {}
        for name in sorted(z.namelist()):
            h = hashlib.sha256()
            with z.open(name) as f:
                for block in iter(lambda:f.read(4*1024*1024), b''):
                    h.update(block)
            member_hashes[name] = {'sha256': h.hexdigest(), 'bytes': z.getinfo(name).file_size}
    def prior(series, t, minutes):
        # At equal timestamps, use deterministic maximum value; never later time.
        i = bisect.bisect_right(series, (t, math.inf))-1
        if i < 0 or t-series[i][0] > minutes*60:
            return None
        return series[i]
    for r in survey + original_test:
        t = timestamp(r['time'])
        sources = [('prior_'+key, sensors.get((r['id_participant'],key),[]),60) for key in SENSORS]
        sources += [('weather_'+key,values,15) for key,values in sorted(weather.items())]
        for key, series, limit in sources:
            match = prior(series,t,limit)
            r[key] = '' if match is None else format(match[1],'.12g')
            r[key+'_age_minutes'] = '' if match is None else format((t-match[0])/60,'.12g')
            if match is not None:
                assert 0 <= t-match[0] <= limit*60
                provenance.append({'id_unique':r['id_unique'], 'feature':key,
                                   'query_epoch':format(t,'.6f'), 'source_epoch':format(match[0],'.6f'),
                                   'max_age_minutes':limit})
    assert len({r['id_unique'] for r in survey}) == 1680
    counts = collections.Counter(r['id_participant'] for r in survey)
    assert len(counts) == 48 and set(counts.values()) == {35}
    return survey, original_test, inventory, member_hashes, provenance


def partitions(survey, seed=2026):
    people = sorted({r['id_participant'] for r in survey}, key=lambda p:hashlib.sha256(
        f'city-heat-noise-participants-v1\0{seed}\0{p}'.encode()).hexdigest())
    assignment = {p:'train' if i < 28 else 'validation' if i < 38 else 'heldout' for i,p in enumerate(people)}
    split = collections.defaultdict(list)
    for r in sorted(survey, key=lambda r:(r['id_participant'], timestamp(r['time']), int(r['id_unique']))):
        split[assignment[r['id_participant']]].append(r)
    return split, assignment
