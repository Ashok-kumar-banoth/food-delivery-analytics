"""Transactional immutable snapshot ingestion, rejection and reconciliation."""
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import date
from pathlib import Path
from .generate import FIELDS

ROOT = Path(__file__).resolve().parents[1]
FACT = tuple(x for x in FIELDS if x not in ("zone", "cuisine")) + ("source_sha",)
NUMS = set(FIELDS) - {"order_id","day","customer_id","zone","cuisine","status"}
OPTIONAL = {"rain","prep_min","travel_min"}

def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def clean(row):
    if set(row) != set(FIELDS) or any(v is None for v in row.values()):
        raise ValueError("bad_schema")
    r = {k: v.strip() for k,v in row.items()}
    for k in NUMS:
        r[k] = None if r[k] == "" and k in OPTIONAL else int(r[k])
    day = date.fromisoformat(r["day"])
    if day.isoformat() != r["day"] or not all(r[k] for k in ("order_id","customer_id","zone","cuisine")):
        raise ValueError("missing_identity")
    if not (0 <= r["minute"] < 1440 and r["restaurant_id"] > 0 and 0 < r["distance_m"] <= 100000
        and r["rain"] in (None,0,1) and r["queue"] >= 0 and r["couriers"] > 0 and r["items"] > 0
        and 0 <= r["discount_cents"] <= r["subtotal_cents"] and r["delivery_fee_cents"] >= 0 and r["promise_min"] > 0):
        raise ValueError("invalid_domain")
    if r["status"] == "delivered":
        if not all(r[x] is not None and 0 < r[x] <= 720 for x in ("prep_min","travel_min")):
            raise ValueError("invalid_duration")
    elif r["status"] != "cancelled" or any(r[x] is not None for x in ("prep_min","travel_min")):
        raise ValueError("invalid_status")
    r["source_sha"] = hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",",":")).encode()).hexdigest()
    return r

def ingest(conn, path):
    conn.executescript((ROOT/"sql/schema.sql").read_text(encoding="utf-8"))
    counts, rejected = Counter(), []
    with open(path, encoding="utf-8", newline="") as stream, conn:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("unexpected CSV header")
        for line, raw in enumerate(reader, 2):
            counts["input"] += 1
            try:
                r = clean(raw)
                existing = conn.execute("SELECT source_sha FROM fact_order WHERE order_id=?", (r["order_id"],)).fetchone()
                if existing:
                    if existing[0] != r["source_sha"]:
                        raise ValueError("conflicting_order")
                    counts["duplicate"] += 1
                    continue
                rest = conn.execute("SELECT zone,cuisine FROM dim_restaurant WHERE restaurant_id=?", (r["restaurant_id"],)).fetchone()
                if rest and tuple(rest) != (r["zone"],r["cuisine"]):
                    raise ValueError("conflicting_restaurant")
            except (ValueError, TypeError) as exc:
                counts["rejected"] += 1
                rejected.append({"line":line,"reason":str(exc) if str(exc) in {"bad_schema","missing_identity","invalid_domain","invalid_duration","invalid_status","conflicting_order","conflicting_restaurant"} else "invalid_type"})
                continue
            day = date.fromisoformat(r["day"])
            conn.execute("INSERT INTO dim_date VALUES (?,?,?) ON CONFLICT DO NOTHING", (r["day"],day.weekday(),r["day"][:7]))
            conn.execute("INSERT INTO dim_customer VALUES (?) ON CONFLICT DO NOTHING", (r["customer_id"],))
            conn.execute("INSERT INTO dim_restaurant VALUES (?,?,?) ON CONFLICT DO NOTHING", (r["restaurant_id"],r["zone"],r["cuisine"]))
            conn.execute(f"INSERT INTO fact_order ({','.join(FACT)}) VALUES ({','.join('?' for _ in FACT)})", tuple(r[k] for k in FACT))
            counts["inserted"] += 1
    report = {k:counts[k] for k in ("input","inserted","duplicate","rejected")}
    report["input_sha256"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    report["rejections"] = rejected
    assert report["input"] == report["inserted"]+report["duplicate"]+report["rejected"]
    return report

def reconcile(conn):
    f = conn.execute("SELECT COUNT(*),SUM(CASE WHEN status='delivered' THEN subtotal_cents-discount_cents+delivery_fee_cents ELSE 0 END) FROM fact_order").fetchone()
    m = conn.execute("SELECT COUNT(*),SUM(net_order_cents),SUM(CASE WHEN rain IS NULL THEN 1 ELSE 0 END) FROM order_mart").fetchone()
    if tuple(f) != tuple(m)[:2] or conn.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("warehouse reconciliation failed")
    return {"orders":m[0], "net_order_cents":m[1] or 0,"missing_rain":m[2] or 0}
