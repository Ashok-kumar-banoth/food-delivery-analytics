# Design, provenance, and evaluation contract

## Original project audit
Roadmap: PostgreSQL/Power BI, fact/dimension tables, SQL KPIs. Latest resume lists Food Delivery (SQL/BI); no URL in roadmap. GitHub account repository search returned no matching food/delivery repository, code search no result, likely coursework repositories inspected; original dataset, PBIX and queries unavailable. This is a new independent reconstruction, not an audit or repair of unseen original code. No claim about the original dataset's license. Synthetic fixture is generated here from invented distributions; permission to run the generator does not depend on third-party datasets. The code has no external asset dependency; repository does not assert a software license on the owner's behalf.

## Grain and data dictionary
One fact row per immutable terminal order; one date per ISO local calendar date, one restaurant (static zone, cuisine), one fictional customer ID. Foreign keys and primary keys enforced. Raw CSV contains no personal identifiers beyond invented opaque keys, no precise addresses, bank/payment details or real restaurants. One fictitious currency unit = 100 integer minor units.
| Column | Meaning / availability |
|---|---|
| order_id, customer_id, restaurant_id | Synthetic stable identifiers; not model features |
| day, minute, weekday | Order date, minute since midnight, weekday Monday=0 |
| zone, cuisine | Static restaurant attributes known at order time (zone not customer location) |
| distance_m | Estimated route meters, order time |
| rain | Binary forecast/condition at order time; missing deliberately |
| queue, couriers | Kitchen backlog and nominal available couriers observed at order time |
| items | Basket count |
| subtotal_cents, discount_cents, delivery_fee_cents | Nonnegative minor units; discount ≤ subtotal |
| promise_min | Original quoted deadline at order time |
| status | Terminal delivered/cancelled; outcome, not predictor |
| prep_min, travel_min | Realized elapsed components; nullable only for cancelled |
| source_sha | Canonical normalized record SHA256 including dimension fields |
| peak | 11:30–13:59 or 18:00–21:29 order-time window |
| duration_min, late | Sum of realized components; strict > original promise; null for cancellations |
| net_order_cents | Delivered subtotal minus discount plus fee; 0 for cancellation |

Generator is deliberately transparent: 120 days, 60 restaurants, up to 1,600 customers, demand rises on weekends and over time, queue rises at meal peaks, prep relates to item count/load/kitchen, travel relates to distance/rain/load, noise, and an April East-zone shift. Rain frequency also rises in April. Cancellation sampling depends on peak/rain/load. These are programmed mechanisms, not discoveries about a real market. No true customer churn, inventory, merchant payout, costs, taxes, refunds, payment capture, courier tracking or customer-level geography. Do not infer them. The generator injects 38 exact replays and seven negative discounts; missing rain remains usable, cancelled durations absent by design. Invalid domains and identity conflicts are rejected, not imputed. No trimming of long but valid outcomes.

## Ingestion
CSV header must exactly match schema. Normalization and domain checks precede transactional insert. Exact repeated canonical hashes are no-ops; conflicting ID or changed restaurant metadata is quarantined (line and reason, no raw data copy). Each batch satisfies input = inserted + duplicate + rejected. Foreign keys enforced and fact count/money sum reconciled to mart. All SQL queries use parameters for UI inputs. SQLite default is single-user; concurrent ingestion and audited event updates are not supported. Source record hash is integrity evidence, not source authenticity. PostgreSQL parity loader copies validated tables into an empty database and executes global KPI query; it is not an incremental PostgreSQL CDC implementation.

## Business definitions
- volume = count of all orders; cancelled fraction = cancelled / all; late rate = delivered later than promise / delivered with duration. Average delivery and component means use delivered orders only. SQL NULL prevents denominator contamination.
- net order value = sum(delivered subtotal - discount + fee); not platform revenue or profit. Delivered AOV divides net by delivered count. Pricing summaries keep numerator components.
- frequency bands use delivered orders in selected filters; not propensity segments.
- 30-day repeat = eligible customers with another delivery on a later calendar day within 30 days of first observed delivered order / eligible customers. Eligibility requires a complete follow-up window. Excludes same-calendar-day repeats; not acquisition/churn or full customer lifetime retention. Global cohort ignores dashboard date/zone filters intentionally.
- Zone reflects restaurant location; no route maps or customer geography inferred.

## Statistical protocol
Prespecified contrasts: peak/nonpeak, ≥5 km/shorter, queue>couriers/otherwise. Within each day compute group means of delivered durations; subtract and equally weight 120 paired day differences. Nonparametric paired Wilcoxon signed-rank test (requires independent, approximately symmetric paired differences, not a general test of mean difference); Holm step-down correction across three tests. Report mean duration difference, standardized paired difference (mean / SD of paired differences), 3,000 day-bootstrap percentile CIs. Bootstrap is conditional on generated dataset and assumes iid day blocks; autocorrelation and repeated entities remain limitations. Spearman rank correlation for distance, descriptive rain × zone × peak strata; no adjustment guarantees causal effect. A causal study would require randomization or credible confounder control and operational measurement.

## Prediction
Order-time contract: only distance, rain, queue, courier count, items, minute, weekday, peak, zone, cuisine. No actual prep, travel, status, future aggregations, or realized money. Model conditional on eventual completion; cancellation selection and inability to know completed set at decision time are explicit limitations. Split entire dates: 60 train, 15 validation, 15 calibration, 30 test. All first orders next day after morning; synthetic outcomes resolve before next day's order activity. Train-only median imputation + missing flags, scaling, one-hot categories with unknown handling. No customer or restaurant identifiers. Compare train median, four distance bands, Ridge alphas 1/30, HGB max leaves 15/31. Select minimum validation MAE, refit on train+validation; untouched calibration absolute residual quantile ceil((n+1)*.9); untouched test. Split-conformal coverage requires exchangeability, not guaranteed under temporal drift. Report MAE, RMSE, bias, p90 absolute error, zone and weekly performance, missing-weather stress, diagnostic permutation importance and paired day-block MAE gain interval. No test-based tuning.
 
Retrospective triage: rank by predicted duration minus promised duration; compare equal daily floor(10%) review budget, minimum one. Distance and seeded random baselines; compare late capture, precision and recall, ties order ID. This is not an online policy or counterfactual impact estimate. A production policy must score arrivals as they happen, model non-completion, validate alert cost/benefit prospectively and monitor drift.
