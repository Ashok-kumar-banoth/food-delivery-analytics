"""Local-only interactive BI; uses the exact warehouse KPI queries."""
import argparse
import json
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from .warehouse import connect
from .analytics import bounds,query

STYLE="""
*{box-sizing:border-box}body{font:15px system-ui,sans-serif;background:#f4f7fa;color:#183047;margin:0}
main{max-width:1180px;margin:auto;padding:32px}h1{font-size:30px;margin:0}h2{font-size:20px;margin:0 0 15px}
header p,.muted{color:#53697b}header{margin-bottom:26px}form{display:flex;gap:15px;align-items:end;flex-wrap:wrap;background:#fff;border:1px solid #dce4ea;padding:18px;border-radius:12px}
label{display:grid;gap:5px;font-weight:600}input,select,button{font:inherit;padding:9px;border-radius:6px;border:1px solid #bac9d2;background:white}button{background:#0c6472;color:white;border:0;cursor:pointer}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0}.card,section{background:white;padding:18px;border:1px solid #dce4ea;border-radius:12px}
.card strong{display:block;font-size:26px;margin-top:8px}.card span{font-size:13px;color:#53697b}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}section{margin:0 0 16px;overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:right;padding:9px;border-bottom:1px solid #e8eef2;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{background:#eff5f7}
.bar{height:12px;background:#168c8c;border-radius:3px;display:inline-block;min-width:1px}.bars{display:grid;grid-template-columns:90px 1fr 55px;gap:7px;align-items:center}.bars span{font-size:12px}
.banner{background:#e5f2f3;padding:14px;border-radius:8px;color:#254a55;margin-bottom:16px}.pill{font-size:12px;color:#0c6472;font-weight:700}footer{color:#53697b;font-size:12px}
@media(max-width:800px){main{padding:18px}.grid{grid-template-columns:1fr}}
"""
def fmt(v,k=""):
    if v is None:return "—"
    if "cents" in k:return f"{v/100:,.2f}"
    if "rate" in k or "repeat_30d"==k:return f"{v:.1%}"
    if isinstance(v,float):return f"{v:.2f}"
    return str(v)

def table(rows):
    if not rows:return "<p>No records for this selection.</p>"
    cols=list(rows[0])
    return "<table><thead><tr>"+"".join("<th>"+escape(k.replace("_"," ").replace("cents","CU"))+"</th>" for k in cols)+"</tr></thead><tbody>"+"".join("<tr>"+"".join("<td>"+escape(fmt(row[k],k))+"</td>" for k in cols)+"</tr>" for row in rows)+"</tbody></table>"

def page(conn,report_path,start=None,end=None,zone="All"):
    lo,hi=bounds(conn)
    zones=["All"]+[r[0] for r in conn.execute("SELECT DISTINCT zone FROM dim_restaurant ORDER BY zone")]
    start,end=start or lo,end or hi
    if not (date.fromisoformat(start)<=date.fromisoformat(end) and lo<=start<=end<=hi and zone in zones):
        raise ValueError("Invalid date range or zone")
    q=lambda name:query(conn,name,start,end,zone)
    k=q("kpis")[0]
    names=[("Orders","orders"),("Delivered","delivered"),("Cancellation rate","cancellation_rate"),("Late / delivered","late_rate_delivered"),("Mean ETA (min)","mean_delivery_min"),("Net order value (CU)","net_order_cents")]
    cards="".join(f'<div class="card"><span>{label}</span><strong>{fmt(k[key],key)}</strong></div>' for label,key in names)
    opts="".join(f'<option {"selected" if z==zone else ""}>{escape(z)}</option>' for z in zones)
    daily=q("daily")
    max_n=max([x["orders"] for x in daily],default=1)
    bars="".join(f'<span>{escape(x["day"])}</span><div><span class="bar" style="width:{100*x["orders"]/max_n:.2f}%"></span></div><span>{x["orders"]}</span>' for x in daily)
    model=json.loads(Path(report_path).read_text(encoding="utf-8"))["model"]
    metrics=[{"model":key,**val} for key,val in model["test"].items()]
    zone_errors=[{"zone":z,**val} for z,val in model["zone_errors"].items()]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FoodOps | Delivery analytics</title><style>{STYLE}</style></head><body><main>
<header><div class="pill">FOODOPS / ANALYTICS</div><h1>Delivery operations overview</h1><p>Explore orders, fulfillment and net order value (fictional currency units, CU).</p></header>
<div class="banner"><strong>Synthetic data only.</strong> All rows are generated; findings illustrate analytical methods, not actual business impact.</div>
<form><label>Start<input type="date" name="start" min="{lo}" max="{hi}" value="{start}"></label><label>End<input type="date" name="end" min="{lo}" max="{hi}" value="{end}"></label><label>Zone<select name="zone">{opts}</select></label><button>Apply filters</button></form>
<div class="cards">{cards}</div><div class="grid">
<section><h2>Daily demand</h2><div class="bars">{bars}</div></section>
<div><section><h2>Fulfillment by zone &amp; peak</h2>{table(q("segments"))}</section><section><h2>Customer frequency</h2>{table(q("customers"))}</section>
<section><h2>Monthly pricing &amp; order value</h2>{table(q("pricing"))}</section></div></div>
<section><h2>Restaurant performance (top 15 by order count)</h2>{table(q("restaurants")[:15])}</section>
<section><h2>30-day repeat cohorts</h2><p class="muted">Global warehouse cohort; ignores selected date/zone filters. First observed delivery is not acquisition. Only mature windows.</p>{table(query(conn,"cohorts"))}</section>
<section><h2>Frozen temporal ETA holdout</h2><p class="muted">Global benchmark, unaffected by dashboard filters. Selected: {escape(model['selected'])}. 90% target interval: observed coverage {model['test_interval_coverage']:.1%}.</p>{table(metrics)}<h2>Zone error diagnostics</h2>{table(zone_errors)}<h2>Retrospective 10% capacity screening</h2>{table([{"ranking":key,**value} for key,value in model["triage"].items()])}</section>
<footer>SQL and model reports are reproducible offline. Net order value is not platform revenue or profit.</footer></main></body></html>"""

def main():
    p=argparse.ArgumentParser();p.add_argument("--work",default="work");p.add_argument("--port",type=int,default=8501);a=p.parse_args()
    work=Path(a.work)
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parts=urlsplit(self.path)
            if parts.path!="/":self.send_error(404);return
            try:
                params={k:v[0] for k,v in parse_qs(parts.query).items() if k in {"start","end","zone"}}
                with connect(work/"orders.sqlite") as conn:
                    html=page(conn,work/"report.json",**params).encode()
            except (ValueError,TypeError):
                self.send_error(400,"Invalid filter");return
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(html)));self.end_headers();self.wfile.write(html)
    if not (work/"orders.sqlite").is_file():p.error("Run foodops.cli run first")
    print(f"Local dashboard: http://127.0.0.1:{a.port}")
    ThreadingHTTPServer(("127.0.0.1",a.port),Handler).serve_forever()
if __name__=="__main__":main()
