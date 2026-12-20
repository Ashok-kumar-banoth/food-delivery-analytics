"""Order-time ETA; no realized components, cancellation or outcome leakage."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.inspection import permutation_importance
from threadpoolctl import threadpool_limits

NUM = ["distance_m","rain","queue","couriers","items","minute","weekday","peak"]
CAT = ["zone","cuisine"]
FEATURES = NUM + CAT
TARGET = "duration_min"
SEED = 42

def split(df):
    dates = sorted(df.day.unique())
    if len(dates) != 120:
        raise ValueError("benchmark requires 120 days")
    return [df[df.day.isin(dates[a:b])].copy() for a,b in [(0,60),(60,75),(75,90),(90,120)]]

def pipeline(est):
    prep=ColumnTransformer([
        ("num",make_pipeline(SimpleImputer(strategy="median",add_indicator=True),StandardScaler()),NUM),
        ("cat",OneHotEncoder(handle_unknown="ignore",sparse_output=False),CAT)])
    return make_pipeline(prep,est)

def score(y,p):
    err=np.asarray(p)-np.asarray(y)
    return {"mae":float(np.abs(err).mean()),"rmse":float(np.sqrt(np.mean(err**2))),
            "bias":float(err.mean()),"p90_absolute_error":float(np.quantile(np.abs(err),.9))}

def evaluate(frame):
    data=frame[frame.status=="delivered"].sort_values(["day","minute","order_id"]).reset_index(drop=True)
    train,val,cal,test=split(data)
    med=float(train[TARGET].median())
    boundaries=[0,2500,5000,7500,100001]
    binmed=train.groupby(pd.cut(train.distance_m,boundaries),observed=False)[TARGET].median()
    def band(df):
        return pd.cut(df.distance_m,boundaries).map(binmed).astype(float).fillna(med).to_numpy()
    candidates={"ridge_1":Ridge(alpha=1),"ridge_30":Ridge(alpha=30),
        "hgb_15":HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=15,l2_regularization=1,random_state=SEED),
        "hgb_31":HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=31,l2_regularization=1,random_state=SEED)}
    validation={"median":score(val[TARGET],np.full(len(val),med)),"distance_band":score(val[TARGET],band(val))}
    fitted={}
    with threadpool_limits(limits=1):
        for name,est in candidates.items():
            mdl=pipeline(est).fit(train[FEATURES],train[TARGET])
            fitted[name]=mdl
            validation[name]=score(val[TARGET],mdl.predict(val[FEATURES]))
        best=min(validation,key=lambda k:validation[k]["mae"])
        # Refit selected recipe with train+validation; calibration remains untouched.
        fit=pd.concat([train,val])
        final_med=float(fit[TARGET].median())
        final_bins=fit.groupby(pd.cut(fit.distance_m,boundaries),observed=False)[TARGET].median()
        def final_band(df):
            return pd.cut(df.distance_m,boundaries).map(final_bins).astype(float).fillna(final_med).to_numpy()
        mdl=None if best not in candidates else pipeline(candidates[best]).fit(fit[FEATURES],fit[TARGET])
        def predict(df):
            if best=="median": return np.full(len(df),final_med)
            if best=="distance_band": return final_band(df)
            return mdl.predict(df[FEATURES])
        cal_p=predict(cal)
        residual=np.sort(np.abs(cal[TARGET].to_numpy()-cal_p))
        # finite-sample split-conformal absolute residual quantile
        k=int(np.ceil((len(residual)+1)*.90))
        if k>len(residual): raise ValueError("insufficient calibration records")
        q=float(residual[k-1])
        p=predict(test)
        test_scores={"median":score(test[TARGET],np.full(len(test),final_med)),
                     "distance_band":score(test[TARGET],final_band(test)),
                     "selected":score(test[TARGET],p)}
        stress=test.copy()
        stress["rain"]=np.nan
        coverage=np.abs(test[TARGET].to_numpy()-p)<=q
        imp={}
        if mdl is not None:
            importance=permutation_importance(mdl,test[FEATURES],test[TARGET],scoring="neg_mean_absolute_error",n_repeats=5,random_state=SEED,n_jobs=1)
            imp=dict(zip(FEATURES,importance.importances_mean.tolist()))
        # Fixed budget, retrospective screening among delivered orders only.
        decision=test[["order_id","day","late","promise_min","distance_m","zone",TARGET]].copy()
        decision["risk_score"]=p-decision.promise_min
        decision["random"]=np.random.default_rng(SEED).random(len(test))
        decision["pred"]=p
        decision["covered"]=coverage
        triage={}
        for key in ("risk_score","distance_m","random"):
            chosen=pd.concat([g.sort_values([key,"order_id"],ascending=[False,True]).head(max(1,int(len(g)*.1))) for _,g in decision.groupby("day")])
            triage[key]={"flagged":len(chosen),"late_captured":int(chosen.late.sum()),
                "precision":float(chosen.late.mean()),"recall":float(chosen.late.sum()/decision.late.sum())}
        zones={str(z):dict(score(g[TARGET],g.pred),n=len(g),coverage=float(g.covered.mean())) for z,g in decision.groupby("zone")}
        weeks={str(i):dict(score(g[TARGET],g.pred),n=len(g),coverage=float(g.covered.mean())) for i,g in decision.groupby((pd.to_datetime(decision.day)-pd.to_datetime(decision.day.min())).dt.days//7)}
        # Conditional paired day-block bootstrap of MAE improvement vs median.
        delta=pd.DataFrame({"day":test.day,"delta":np.abs(test[TARGET]-final_med)-np.abs(test[TARGET]-p)})
        daydelta=delta.groupby("day").delta.mean().to_numpy()
        boot=np.random.default_rng(SEED).choice(daydelta,(3000,len(daydelta)),replace=True).mean(axis=1)
        return {"split":[{"start":x.day.min(),"end":x.day.max(),"n":len(x)} for x in [train,val,cal,test]],
            "validation":validation,"selected":best,"test":test_scores,
            "calibration_radius_min":q,"test_interval_coverage":float(coverage.mean()),
            "interval_width_min":2*q,"all_rain_missing":score(test[TARGET],predict(stress)),
            "zone_errors":zones,"weekly_errors":weeks,"permutation_mae_increase":imp,
            "day_weighted_mae_gain_ci95":np.quantile(boot,[.025,.975]).tolist(),
            "triage":triage,"test_late":int(decision.late.sum()),
            "limitations":"Conditional delivered-order model; cancellations excluded. Daily top-10% retrospective triage assumes daily batch, not real-time scheduling. Coverage not guaranteed under temporal shift."}
