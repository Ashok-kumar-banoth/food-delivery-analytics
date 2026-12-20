"""Fit the frozen chosen recipe on pre-calibration delivered orders; score one new order."""
import argparse,json
from pathlib import Path
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from .model import FEATURES,TARGET,split,pipeline,SEED
from .warehouse import connect

def score(work,record):
    work=Path(work)
    if set(record)!=set(FEATURES):raise ValueError(f"Expected exactly {FEATURES}")
    if not (0<record["distance_m"]<=100000 and record["rain"] in (None,0,1) and record["queue"]>=0
        and record["couriers"]>0 and record["items"]>0 and 0<=record["minute"]<1440
        and 0<=record["weekday"]<=6 and record["peak"]==int(690<=record["minute"]<=839 or 1080<=record["minute"]<=1289)
        and isinstance(record["zone"],str) and isinstance(record["cuisine"],str)):
        raise ValueError("Invalid order-time features")
    with connect(work/"orders.sqlite") as c:
        df=pd.read_sql_query("SELECT * FROM order_mart WHERE status='delivered' ORDER BY day,minute,order_id",c)
    report=json.loads((work/"report.json").read_text(encoding="utf-8"))["model"]
    train,val,_,_=split(df);fit=pd.concat([train,val]);chosen=report["selected"]
    new=pd.DataFrame([record],columns=FEATURES)
    new["rain"]=pd.to_numeric(new["rain"],errors="coerce")
    with threadpool_limits(limits=1):
        if chosen=="median":
            pred=float(fit[TARGET].median())
        elif chosen=="distance_band":
            edges=[0,2500,5000,7500,100001]
            med=fit.groupby(pd.cut(fit.distance_m,edges),observed=False)[TARGET].median()
            pred=float(pd.cut(new.distance_m,edges).map(med).astype(float).fillna(fit[TARGET].median()).iloc[0])
        else:
            est=Ridge(alpha=int(chosen.split("_")[1])) if chosen.startswith("ridge") else HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=int(chosen.split("_")[1]),l2_regularization=1,random_state=SEED)
            pred=float(pipeline(est).fit(fit[FEATURES],fit[TARGET]).predict(new)[0])
    q=report["calibration_radius_min"]
    return {"predicted_minutes":pred,"nominal_90pct_interval":[max(0,pred-q),max(0,pred+q)],"model":chosen,"warning":"Synthetic training; conditional on completion, not a production ETA."}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",default="work");p.add_argument("--input",required=True);a=p.parse_args()
    print(json.dumps(score(a.work,json.loads(Path(a.input).read_text(encoding="utf-8"))),indent=2))
