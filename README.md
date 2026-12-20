# FoodOps — Food Delivery Analytics

End-to-end analytics engineering and operational decision support. Reconstructed from the documented PostgreSQL/Power BI coursework foundation; original repository, dataset, SQL and PBIX were unavailable. **All data and results in this repository are synthetic; no real customers or transactions.**

## Business questions
- Which zones and windows exhibit elevated late delivery rates, cancellations and kitchen/travel delays?
- How do order counts, discounts, fees, net order value and repeat ordering vary over time?
- Can order-time information improve ETA versus a historical median and a distance-band baseline?
- Given a fixed review budget, which completed orders would a retrospective risk ranking have highlighted?

## Reproduce (Windows PowerShell, Python 3.11)

```powershell
cd C:\Users\Admin\Desktop\IITB\placements\upgraded
git clone https://github.com/Ashok-kumar-banoth/food-delivery-analytics.git
cd food-delivery-analytics
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OMP_NUM_THREADS="1"
$env:OPENBLAS_NUM_THREADS="1"
$env:MKL_NUM_THREADS="1"
.\.venv\Scripts\python.exe -m foodops.cli run --out work
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m foodops.verify results/reference_report.json work/report.json
.\.venv\Scripts\python.exe -m foodops.score --input docs/example_order.json
.\.venv\Scripts\python.exe -m foodops.dashboard --work work
```

Open http://127.0.0.1:8501. No cloud services, API tokens, real records or GPU needed. Internet is required for first dependency install; run thereafter offline. On Linux replace the interpreter with `.venv/bin/python`. `work/` is ignored and contains regenerated data, SQLite DB, numeric report and timing environment. `run` resets its generated DB; `ingest <csv> <db>` incrementally appends immutable validated snapshots and rejects conflicting identities.

Optional PostgreSQL: use a dedicated empty PostgreSQL 16 database, install its official client (`psql`) and set standard PGHOST, PGPORT, PGUSER, PGDATABASE and PGPASSWORD environment variables privately. Run `python -m foodops.postgres work/orders.sqlite`. This loads the validated star schema transactionally using COPY and checks global KPI parity against SQLite. It does not operate on a production database. SQLite is the portable default; cohort syntax uses SQLite date arithmetic.

## Architecture

```mermaid
flowchart LR
 A[Seeded synthetic terminal snapshots] --> B[CSV validation and row SHA256]
 B --> Q[Aggregate quality and rejection report]
 B --> D[Star schema: date, customer, restaurant, order]
 D --> M[SQL order mart and reconciliation]
 M --> K[KPI / cohort / operational queries]
 M --> S[Day-block statistical tests]
 M --> T[Chronological ETA benchmark]
 K --> U[Local interactive dashboard]
 T --> U
 T --> R[Order-time CLI scoring]
 D --> P[Optional PostgreSQL parity load]
```

## Measured pilot (seed 842, Jan–Apr 2025, synthetic)
| Evidence | Observed |
|---|---:|
| Valid orders | 18,760 |
| Delivered / cancelled | 17,875 / 885 |
| Raw rows / duplicates / rejected | 18,805 / 38 / 7 |
| Late among delivered | 35.19% |
| Net order value (fictional CU) | 693,286.80 |
| Peak vs nonpeak day-paired mean ETA gap | +5.26 min (95% day bootstrap 4.96–5.56) |
| Frozen final test deliveries | 4,653 |
| Median / distance-band / selected Ridge test MAE | 8.68 / 6.98 / 5.11 min |
| Selected test RMSE | 6.40 min |
| 90% nominal interval observed coverage | 88.97% |
| Late flags captured at equal daily budget | 415/454 model-ranked flags, 298/454 distance-ranked flags, 157/454 random flags |

Ridge wins validation narrowly over HGB; selection uses validation MAE only, then refits on train+validation. Test MAE is 41.1% lower than overall median and 26.7% lower than distance-band median; **not real-world improvement**. The top-10% triage is a retrospective batch ranking conditional on delivered orders; it cannot claim avoided delays or identify the actual set of orders to review in real time.

See [design and data dictionary](docs/DESIGN.md), [business insight memo](docs/INSIGHTS.md), [interview preparation](docs/INTERVIEW.md), [full results](results/reference_report.json), and [runtime metadata](results/linux_runtime.json). No Power BI PBIX is claimed: the local dashboard reproduces SQL output directly. No external dataset is redistributed.
