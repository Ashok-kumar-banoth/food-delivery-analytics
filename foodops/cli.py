import argparse
import json
import logging
import platform
import time
from pathlib import Path
import pandas as pd
import numpy as np
import scipy
import sklearn
from .generate import generate
from .warehouse import connect,ingest,reconcile
from .analytics import report
from .statistics import analyze
from .model import evaluate

def run(out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    raw=out/"orders.csv"
    db=out/"orders.sqlite"
    # Run from clean state; incremental ingest is separately exposed.
    if db.exists(): db.unlink()
    generator=generate(raw)
    with connect(db) as conn:
        start=time.perf_counter()
        quality=ingest(conn,raw)
        load_s=time.perf_counter()-start
        start=time.perf_counter()
        replay=ingest(conn,raw)
        replay_s=time.perf_counter()-start
        integrity=reconcile(conn)
        analytics=report(conn)
        frame=pd.read_sql_query("SELECT * FROM order_mart ORDER BY day,minute,order_id",conn)
    result={"dataset":"synthetic-v1","generator":generator,"quality":quality,"replay":replay,"integrity":integrity,
            "analytics":analytics,"statistics":analyze(frame),"model":evaluate(frame)}
    (out/"report.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8")
    (out/"runtime.json").write_text(json.dumps({"python":platform.python_version(),"platform":platform.platform(),"numpy":np.__version__,"pandas":pd.__version__,"scipy":scipy.__version__,"sklearn":sklearn.__version__,"load_seconds":load_s,"replay_seconds":replay_s},indent=2)+"\n",encoding="utf-8")
    logging.info("Inserted %s; rejected %s; replay inserted %s", quality["inserted"],quality["rejected"],replay["inserted"])
    return result

def main():
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    r=sub.add_parser("run");r.add_argument("--out",default="work")
    r=sub.add_parser("ingest");r.add_argument("csv");r.add_argument("db")
    a=p.parse_args()
    if a.cmd=="run": run(a.out)
    else:
        with connect(a.db) as c: print(json.dumps({"quality":ingest(c,a.csv),"integrity":reconcile(c)},indent=2))
if __name__=="__main__": main()
