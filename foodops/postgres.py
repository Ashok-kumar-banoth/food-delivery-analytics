"""Load validated SQLite staging into PostgreSQL, then reconcile SQL KPIs.
Requires a dedicated empty PostgreSQL database and psql on PATH.
The SQL warehouse DDL is shared except view syntax; no credentials are logged.
"""
import argparse
import csv
import json
import subprocess
import tempfile
from pathlib import Path
from .warehouse import ROOT,connect
from .analytics import query
from .verify import compare

def run(db):
    # psql reads PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD from environment.
    def psql(sql):
        return subprocess.run(["psql","-X","-q","-v","ON_ERROR_STOP=1","-At"],input=sql,text=True,
                              capture_output=True,check=True).stdout.strip()
    with connect(db) as c,tempfile.TemporaryDirectory() as tmp:
        schema=(ROOT/"sql/schema.sql").read_text(encoding="utf-8").replace("CREATE VIEW IF NOT EXISTS","CREATE OR REPLACE VIEW")
        # Dedicated empty DB: guard against overwriting preexisting relations.
        if psql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('dim_date','dim_customer','dim_restaurant','fact_order');")!="0":
            raise ValueError("Use a dedicated empty PostgreSQL database")
        cmds=["BEGIN;",schema]
        for table in ("dim_date","dim_customer","dim_restaurant","fact_order"):
            cur=c.execute(f"SELECT * FROM {table}")
            path=Path(tmp)/f"{table}.csv"
            with path.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow([x[0] for x in cur.description]);w.writerows(cur)
            filename=path.as_posix().replace("'","''")
            cmds.append(f"\\copy {table} FROM '{filename}' WITH (FORMAT csv, HEADER true)")
        cmds.append("COMMIT;")
        psql("\n".join(cmds))
        sql=(ROOT/"sql/kpis.sql").read_text(encoding="utf-8").strip().rstrip(";")
        sql=sql.replace(":start","'2025-01-01'").replace(":end","'2025-04-30'").replace(":zone","'All'")
        pg=json.loads(psql("SELECT row_to_json(t) FROM ("+sql+") t;"))
        compare(query(c,"kpis")[0],pg)
        print("PostgreSQL / SQLite KPI parity verified",json.dumps(pg))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("db");a=p.parse_args();run(a.db)
