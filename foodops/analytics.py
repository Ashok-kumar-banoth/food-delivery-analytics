from .warehouse import ROOT

def bounds(conn):
    return tuple(conn.execute("SELECT MIN(day),MAX(day) FROM fact_order").fetchone())

def query(conn, name, start=None, end=None, zone="All"):
    lo,hi=bounds(conn)
    return [dict(r) for r in conn.execute((ROOT/f"sql/{name}.sql").read_text(encoding="utf-8"),
        {"start":start or lo,"end":end or hi,"zone":zone})]

def report(conn):
    return {name:query(conn,name) for name in ("kpis","segments","cohorts","restaurants","daily","pricing","customers")}
