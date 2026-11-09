"""Frozen modest CPU study. No model APIs; heldout never selects candidates."""
import os
os.environ.update(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2")
import csv
import hashlib
import json
from pathlib import Path
import resource
import time
import numpy as np
import sklearn
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from audit import HERE, REPO, read_train, history_key
from grader import TARGETS, COLUMNS, metrics
from prepare import partition, sha, js, csvout


def scores(y, p):
    return {r: metrics(y.tolist(), p.tolist(), r)[0] for r in ["A", "B"]}


def main():
    dest = HERE / "study"
    dest.mkdir(exist_ok=False)
    protocol = json.loads((HERE / "consequence-protocol.json").read_text())
    js(dest / "protocol-lock.json", {"protocol": protocol, "protocol_sha256": sha(HERE / "consequence-protocol.json"),
        "study_code_sha256": sha(Path(__file__)), "source_audit_sha256": sha(HERE / "sources/source-audit.json"),
        "split_code_sha256": sha(HERE / "prepare.py"), "status": "frozen before fits and policy scoring"})
    audit = json.loads((HERE / "sources/source-audit.json").read_text())
    original, _, _ = read_train(REPO / audit["assets"]["train.csv"]["path"])
    original.sort(key=lambda r: int(r["Id"]))
    features = json.loads((HERE / "sources/leakage-audit.json").read_text())["common_model_predictors"]
    cohorts = {p: [r for r in original if partition(r, features)[1] == p] for p in ["train", "validation", "heldout"]}
    num = lambda s: np.nan if not s or s.lower() == "nan" else float(s)
    X = {p: np.array([[num(r[c]) for c in features] for r in rs]) for p, rs in cohorts.items()}
    # Only training/validation targets enter fitting and selection below.
    Y = {p: np.array([[float(r[c]) for c in TARGETS] for r in cohorts[p]]) for p in ["train", "validation"]}
    med = np.nanmedian(X["train"], axis=0)
    med = np.where(np.isfinite(med), med, 0)
    missing = {p: np.isnan(x) for p, x in X.items()}
    imputed = {p: np.where(np.isnan(x), med, x) for p, x in X.items()}
    fscale = np.nanmedian(np.abs(imputed["train"]), axis=0)
    fscale = np.where(fscale > 0, fscale, 1)
    Z = {p: np.column_stack([np.sign(x) * np.log1p(np.abs(x) / fscale), missing[p].astype(float)]) for p, x in imputed.items()}
    scaler = StandardScaler().fit(np.column_stack([imputed["train"], missing["train"].astype(float)]))
    scaled = {p: scaler.transform(np.column_stack([x, missing[p].astype(float)])) for p, x in imputed.items()}
    y = Y["train"]
    ys = np.std(y, axis=0)
    ys = np.where(ys > 0, ys, 1)
    ym = np.median(np.abs(y), axis=0)
    ym = np.where(ym > 0, ym, 1)
    predict = {"validation": {}, "heldout": {}}
    runtime = []
    t0 = time.monotonic()
    requested = ["validation", "heldout"]
    def add(name, values, elapsed=0):
        for p in requested:
            v = np.asarray(values[p], dtype=float)
            assert v.shape == (len(cohorts[p]), 9) and np.isfinite(v).all()
            predict[p][name] = v
        runtime.append({"candidate": name, "seconds": elapsed})
    for name, agg in [("train_mean", np.mean), ("train_median", np.median)]:
        add(name, {p: np.tile(agg(y, axis=0), (len(cohorts[p]), 1)) for p in requested})
    history = {}
    for p in cohorts:
        history[p] = np.stack([imputed[p][:, [features.index(t.replace("Q0_", f"Q{q}_")) for t in TARGETS]] for q in [1,2,3,4]], axis=1)
    for name, f in [("q1_persistence",lambda h:h[:,0]), ("q4_persistence",lambda h:h[:,3]),
                    ("past4_mean",lambda h:h.mean(axis=1)), ("past4_median",lambda h:np.median(h,axis=1))]:
        add(name, {p: f(history[p]) for p in requested})
    with threadpool_limits(limits=2):
        for alpha in [1,100]:
            start = time.monotonic()
            model = Ridge(alpha=alpha).fit(scaled["train"], y / ys)
            add(f"ridge_{alpha}", {p: model.predict(scaled[p]) * ys for p in requested}, time.monotonic()-start)
        start = time.monotonic()
        model = Ridge(alpha=10).fit(scaled["train"], (y-history["train"][:,0])/ys)
        add("ridge_residual_10", {p: history[p][:,0]+model.predict(scaled[p])*ys for p in requested}, time.monotonic()-start)
        for leaf in [3,10]:
            start=time.monotonic()
            model=ExtraTreesRegressor(n_estimators=160,min_samples_leaf=leaf,max_features=.8,n_jobs=2,random_state=2026).fit(Z["train"],y/ys)
            add(f"extra_trees_{leaf}",{p:model.predict(Z[p])*ys for p in requested},time.monotonic()-start)
        start=time.monotonic()
        model=ExtraTreesRegressor(n_estimators=160,min_samples_leaf=3,max_features=.8,n_jobs=2,random_state=2026).fit(Z["train"],np.sign(y)*np.log1p(np.abs(y)/ym))
        add("extra_trees_signedlog", {p:(lambda z:np.sign(z)*np.expm1(np.abs(z))*ym)(model.predict(Z[p])) for p in requested},time.monotonic()-start)
        for short,loss in [("squared","squared_error"),("absolute","absolute_error")]:
            start=time.monotonic()
            models=[HistGradientBoostingRegressor(loss=loss,max_iter=120,max_leaf_nodes=15,l2_regularization=1,learning_rate=.06,early_stopping=False,random_state=2026).fit(Z["train"],y[:,j]/ys[j]) for j in range(9)]
            add("hgb_"+short,{p:np.column_stack([m.predict(Z[p])*ys[j] for j,m in enumerate(models)]) for p in requested},time.monotonic()-start)
    names=list(predict["validation"])
    add("common_ensemble",{p:np.mean([predict[p][n] for n in protocol["common_ensemble"]],axis=0) for p in requested})
    names=list(predict["validation"])
    valcomponents={n:{r:metrics(Y["validation"].tolist(),predict["validation"][n].tolist(),r)[1]["per_target"] for r in ["A","B"]} for n in names}
    components={}
    for rule in ["A","B"]:
        selected=[(max if rule=="A" else min)(names,key=lambda n:valcomponents[n][rule][t]) for t in TARGETS]
        components[rule]=dict(zip(TARGETS,selected))
        add("validation_targetwise_"+rule,{p:np.column_stack([predict[p][n][:,j] for j,n in enumerate(selected)]) for p in requested})
    assert list(predict["validation"])==protocol["candidate_order"]
    val={n:scores(Y["validation"],p) for n,p in predict["validation"].items()}
    selected={"A":max(val,key=lambda n:val[n]["A"]),"B":min(val,key=lambda n:val[n]["B"])}
    artifact_hashes={}
    for part in requested:
        artifact_hashes[part]={}
        for n,arr in predict[part].items():
            out=dest/"predictions"/part/(n+".csv")
            csvout(out,COLUMNS,[{"Id":r["Id"],**{t:format(float(v),".17g") for t,v in zip(TARGETS,values)}} for r,values in zip(cohorts[part],arr)])
            artifact_hashes[part][n]=sha(out)
    js(dest/"selection-lock.json",{"selected":selected,"targetwise_components":components,"validation_scores":val,"prediction_sha256":artifact_hashes,
        "heldout_scores_accessed":False,"protocol_sha256":sha(HERE/"consequence-protocol.json"),"tie_break":"first frozen candidate order"})
    # One heldout evaluation, after all choices and predicted artifacts are locked.
    yh=np.array([[float(r[c]) for c in TARGETS] for r in cohorts["heldout"]])
    allheldout={n:scores(yh,p) for n,p in predict["heldout"].items()}
    pa,pb=[predict["heldout"][selected[r]] for r in ["A","B"]]
    gains={"A":allheldout[selected["A"]]["A"]-allheldout[selected["B"]]["A"],
           "B":allheldout[selected["A"]]["B"]-allheldout[selected["B"]]["B"]}
    groupmap={}
    for i,r in enumerate(cohorts["heldout"]):groupmap.setdefault(history_key(r,features),[]).append(i)
    grouped=list(groupmap.values())
    rng=np.random.default_rng(2026)
    boots=[]
    for _ in range(protocol["uncertainty"]["paired_bootstrap_replicates"]):
        idx=np.concatenate([grouped[i] for i in rng.integers(0,len(grouped),len(grouped))])
        ya,yb=scores(yh[idx],pa[idx]),scores(yh[idx],pb[idx])
        boots.append([ya["A"]-yb["A"],ya["B"]-yb["B"]])
    ci={r:list(map(float,np.quantile(np.array(boots)[:,i],[.025,.975]))) for i,r in enumerate(["A","B"])}
    relativeB=gains["B"]/allheldout[selected["A"]]["B"] if allheldout[selected["A"]]["B"] else 0
    passed=gains["A"]>=.01 and gains["B"]>=.02 and relativeB>=.02 and all(ci[r][0]>0 for r in ci)
    pertarget={}
    for rule in ["A","B"]:
        a=metrics(yh.tolist(),pa.tolist(),rule)[1]["per_target"]
        b=metrics(yh.tolist(),pb.tolist(),rule)[1]["per_target"]
        pertarget[rule]={t:(a[t]-b[t] if rule=="A" else a[t]-b[t]) for t in TARGETS}
    result={"status":"executed_once_frozen_validation_selected_exploratory_study","candidate_bank_executed":True,
        "protocol_sha256":sha(HERE/"consequence-protocol.json"),"selection_lock_sha256":sha(dest/"selection-lock.json"),
        "validation_selections":selected,"validation_scores":val,"heldout_all_candidate_scores":allheldout,
        "heldout_policy_scores":{r:allheldout[selected[r]] for r in ["A","B"]},"two_way_gains":gains,
        "B_relative_gain":relativeB,"paired_proxy_group_bootstrap_95pct":ci,"per_target_oriented_own_rule_gains":pertarget,
        "both_point_gains_positive":all(g>0 for g in gains.values()),"main_set_thresholds_pass":bool(passed),
        "scientific_admission":False,"admission_reason":"Even a metric crossover requires genuine-ambiguity, permitted release and timing/entity review; this WAPE pair is an authorized researcher variant.",
        "counts":{p:len(rs) for p,rs in cohorts.items()},"heldout_signature_groups":len(grouped),
        "row_or_target_filtering":False,"zero_reference_entries_in_heldout":int((yh==0).sum()),
        "near_zero_policy":"No individual reference divisions; all zeros/signed values in full target-wise WAPE sums. No epsilon.",
        "deployment_benefit_demonstrated":False,"company_independence_certified":False,"temporal_availability_certified":False,
        "libraries":{"numpy":np.__version__,"sklearn":sklearn.__version__},"model_runtime":runtime,
        "study_seconds":time.monotonic()-t0,"peak_rss_bytes_macos":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "execution_budget_seconds":1800,"normalization":protocol["normalization"],"model_api_calls":0}
    js(dest/"consequences.json",result)
    print(json.dumps({k:result[k] for k in ["validation_selections","two_way_gains","paired_proxy_group_bootstrap_95pct","main_set_thresholds_pass","study_seconds","peak_rss_bytes_macos"]}))


if __name__=="__main__":main()
