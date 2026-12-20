-- Portable SQL: SQLite verification; PostgreSQL-compatible types and constraints.
CREATE TABLE IF NOT EXISTS dim_date (
 day TEXT PRIMARY KEY, weekday INTEGER NOT NULL CHECK(weekday BETWEEN 0 AND 6), month TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_customer (customer_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS dim_restaurant (
 restaurant_id INTEGER PRIMARY KEY, zone TEXT NOT NULL, cuisine TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_order (
 order_id TEXT PRIMARY KEY, day TEXT NOT NULL REFERENCES dim_date(day),
 minute INTEGER NOT NULL CHECK(minute BETWEEN 0 AND 1439),
 customer_id TEXT NOT NULL REFERENCES dim_customer(customer_id),
 restaurant_id INTEGER NOT NULL REFERENCES dim_restaurant(restaurant_id),
 distance_m INTEGER NOT NULL CHECK(distance_m > 0),
 rain INTEGER CHECK(rain IN (0,1)), queue INTEGER NOT NULL CHECK(queue >= 0),
 couriers INTEGER NOT NULL CHECK(couriers > 0), items INTEGER NOT NULL CHECK(items > 0),
 subtotal_cents INTEGER NOT NULL CHECK(subtotal_cents >= 0),
 discount_cents INTEGER NOT NULL CHECK(discount_cents BETWEEN 0 AND subtotal_cents),
 delivery_fee_cents INTEGER NOT NULL CHECK(delivery_fee_cents >= 0),
 promise_min INTEGER NOT NULL CHECK(promise_min > 0),
 status TEXT NOT NULL CHECK(status IN ('delivered','cancelled')),
 prep_min INTEGER, travel_min INTEGER,
 source_sha TEXT NOT NULL,
 CHECK((status='delivered' AND prep_min IS NOT NULL AND travel_min IS NOT NULL AND prep_min > 0 AND travel_min > 0)
 OR (status='cancelled' AND prep_min IS NULL AND travel_min IS NULL))
);
CREATE INDEX IF NOT EXISTS orders_day ON fact_order(day);
CREATE INDEX IF NOT EXISTS orders_customer ON fact_order(customer_id,day);
CREATE INDEX IF NOT EXISTS orders_restaurant ON fact_order(restaurant_id,day);
CREATE VIEW IF NOT EXISTS order_mart AS
 SELECT f.*, d.weekday,d.month,r.zone,r.cuisine,
 CASE WHEN minute BETWEEN 690 AND 839 OR minute BETWEEN 1080 AND 1289 THEN 1 ELSE 0 END AS peak,
 CASE WHEN status='delivered' THEN prep_min+travel_min END AS duration_min,
 CASE WHEN status='delivered' THEN CASE WHEN prep_min+travel_min > promise_min THEN 1 ELSE 0 END END AS late,
 CASE WHEN status='delivered' THEN subtotal_cents-discount_cents+delivery_fee_cents ELSE 0 END AS net_order_cents
 FROM fact_order f JOIN dim_restaurant r ON f.restaurant_id=r.restaurant_id
 JOIN dim_date d ON f.day=d.day;
