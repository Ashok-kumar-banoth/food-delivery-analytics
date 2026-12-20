import csv
import json
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from foodops.generate import generate,FIELDS
from foodops.warehouse import connect,ingest,reconcile,clean
from foodops.analytics import query
from foodops.model import FEATURES,split
from foodops.dashboard import page

class WarehouseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/"orders.csv"
        cls.meta=generate(cls.path,days=120)
        cls.conn=connect(":memory:")
        cls.quality=ingest(cls.conn,cls.path)
    @classmethod
    def tearDownClass(cls):
        cls.conn.close();cls.tmp.cleanup()
    def test_reproducible_bytes(self):
        p=Path(self.tmp.name)/"again.csv";generate(p)
        self.assertEqual(p.read_bytes(),self.path.read_bytes())
    def test_reconciliation(self):
        q=self.quality
        self.assertEqual(q["input"],q["inserted"]+q["duplicate"]+q["rejected"])
        self.assertEqual(q["inserted"],self.meta["generated_unique"])
        self.assertEqual(q["rejected"],7)
        self.assertEqual(q["duplicate"],self.meta["duplicate_rows"])
    def test_replay(self):
        self.assertEqual(ingest(self.conn,self.path)["inserted"],0)
    def test_foreign_keys(self):
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(),[])
    def test_warehouse_mart(self):
        self.assertEqual(reconcile(self.conn)["orders"],self.quality["inserted"])
    def test_no_cancelled_outcomes(self):
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM order_mart WHERE status='cancelled' AND (duration_min IS NOT NULL OR late IS NOT NULL OR net_order_cents!=0)").fetchone()[0],0)
    def test_missing_weather(self):
        self.assertGreater(reconcile(self.conn)["missing_rain"],0)
    def test_kpi_denominators(self):
        k=query(self.conn,"kpis")[0]
        self.assertEqual(k["orders"],k["delivered"]+k["cancelled"])
        late=self.conn.execute("SELECT SUM(late) FROM order_mart").fetchone()[0]
        self.assertAlmostEqual(k["late_rate_delivered"],late/k["delivered"])
        self.assertAlmostEqual(k["cancellation_rate"],k["cancelled"]/k["orders"])
    def test_pricing(self):
        p=query(self.conn,"pricing")
        self.assertEqual(sum(x["gross_food_cents"]-x["discount_cents"]+x["fee_cents"] for x in p),reconcile(self.conn)["net_order_cents"])
    def test_zone_filter(self):
        k=query(self.conn,"kpis",zone="East")[0]
        self.assertEqual(k["orders"],sum(x["orders"] for x in query(self.conn,"segments",zone="East")))
    def test_cohort_maturity(self):
        for row in query(self.conn,"cohorts"):
            self.assertLessEqual(row["repeat_customers"],row["eligible_customers"])
            self.assertTrue(0<=row["repeat_30d"]<=1)
        self.assertNotIn("2025-04",[r["cohort"] for r in query(self.conn,"cohorts")])
    def test_customer_frequency(self):
        self.assertEqual(sum(x["delivered_orders"] for x in query(self.conn,"customers")),query(self.conn,"kpis")[0]["delivered"])
    def test_conflicting_order(self):
        with self.path.open(newline="") as f:raw=next(csv.DictReader(f))
        raw["items"]=str(int(raw["items"])+1)
        p=Path(self.tmp.name)/"conflict.csv"
        with p.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerow(raw)
        self.assertEqual(ingest(self.conn,p)["rejections"][0]["reason"],"conflicting_order")
    def test_feature_contract(self):
        self.assertTrue(set(FEATURES).isdisjoint({"status","prep_min","travel_min","duration_min","late","net_order_cents","source_sha","customer_id","restaurant_id"}))
    def test_chronological_split(self):
        df=pd.read_sql_query("SELECT * FROM order_mart WHERE status='delivered'",self.conn)
        parts=split(df)
        self.assertEqual(sum(len(p) for p in parts),len(df))
        self.assertEqual([p.day.nunique() for p in parts],[60,15,15,30])
        self.assertTrue(all(a.day.max()<b.day.min() for a,b in zip(parts,parts[1:])))
    def test_date_filter(self):
        self.assertEqual(query(self.conn,"kpis",start="2025-01-01",end="2025-01-01")[0]["orders"],query(self.conn,"daily")[0]["orders"])

class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads(Path("work/report.json").read_text(encoding="utf-8"))
    def test_report_reconciles(self):
        self.assertEqual(self.r["integrity"]["orders"],self.r["analytics"]["kpis"][0]["orders"])
    def test_selected_validation_only(self):
        m=self.r["model"]
        self.assertEqual(m["selected"],min(m["validation"],key=lambda k:m["validation"][k]["mae"]))
    def test_triage_budget(self):
        m=self.r["model"]
        self.assertEqual(len({x["flagged"] for x in m["triage"].values()}),1)
        for x in m["triage"].values():
            self.assertAlmostEqual(x["recall"],x["late_captured"]/m["test_late"])
    def test_conformal(self):
        m=self.r["model"];self.assertAlmostEqual(m["interval_width_min"],2*m["calibration_radius_min"])
        self.assertTrue(0<=m["test_interval_coverage"]<=1)
    def test_dashboard(self):
        with connect("work/orders.sqlite") as conn:
            html=page(conn,"work/report.json",zone="East")
            self.assertIn("Synthetic data only",html);self.assertIn("East",html)
            with self.assertRaises(ValueError):page(conn,"work/report.json",zone="<script>")
    def test_holm(self):
        for x in self.r["statistics"]["comparisons"]:
            self.assertGreaterEqual(x["holm_p"],x["paired_wilcoxon_p"])
            self.assertLessEqual(x["ci95"][0],x["difference_min"]);self.assertGreaterEqual(x["ci95"][1],x["difference_min"])
    def test_score_new_order(self):
        from foodops.score import score
        rec=json.loads(Path("docs/example_order.json").read_text(encoding="utf-8"))
        result=score("work",rec)
        self.assertGreater(result["predicted_minutes"],0)
        self.assertLess(result["nominal_90pct_interval"][0],result["predicted_minutes"])
        with self.assertRaises(ValueError):score("work",dict(rec,prep_min=20))
