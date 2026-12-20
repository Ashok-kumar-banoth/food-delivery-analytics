"""Versioned synthetic order process; no downloaded or real customer data."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

START = date(2025, 1, 1)
DAYS = 120
SEED = 842
FIELDS = ("order_id", "day", "minute", "customer_id", "restaurant_id", "zone",
          "cuisine", "distance_m", "rain", "queue", "couriers", "items",
          "subtotal_cents", "discount_cents", "delivery_fee_cents", "promise_min",
          "status", "prep_min", "travel_min")
ZONES = ("Central", "East", "North", "South", "West")
CUISINES = ("Indian", "Asian", "Cafe", "Pizza")

def generate(path, seed=SEED, days=DAYS):
    """Generate terminal order snapshots (immutable); injected defects are explicit."""
    rng = random.Random(seed)
    restaurants = [(i, ZONES[i % 5], CUISINES[i % 4], rng.uniform(-3, 5))
                   for i in range(1, 61)]
    customer_weights = [1 / (i + 25)**0.6 for i in range(1600)]
    rows = []
    for d in range(days):
        day = START + timedelta(days=d)
        weekend = day.weekday() >= 5
        rainy = rng.random() < (0.32 if d >= 90 else 0.18)
        n = 135 + 35 * weekend + rng.randrange(-20, 21) + d // 5
        for _ in range(n):
            rid, zone, cuisine, kitchen = rng.choice(restaurants)
            peak = rng.random() < 0.63
            minute = rng.randint(690, 839) if peak and rng.random() < .42 else (
                rng.randint(1080, 1289) if peak else rng.choice(list(range(540, 690)) + list(range(840, 1080)) + list(range(1290, 1350))))
            dist = rng.randint(500, 8500)
            queue = max(0, int(rng.gauss(7 if peak else 3, 2.5)))
            couriers = max(1, int(rng.gauss(6 if peak else 8, 2)))
            items = rng.randint(1, 6)
            subtotal = items * rng.randint(550, 1650)
            discount = round(subtotal * rng.choice([0, 0, 0, .1, .2]))
            fee = 100 + dist // 30
            promise = 42 + dist // 1000
            prep = max(5, round(10 + 1.9 * items + .9 * queue + kitchen + rng.gauss(0, 4)))
            travel = max(4, round(5 + dist / 340 + 5 * rainy + 4 * (queue > couriers)
                            + 4 * (d >= 90 and zone == "East") + rng.gauss(0, 4)))
            cancel_prob = .025 + .025 * peak + .035 * rainy + .02 * (queue > 10)
            canceled = rng.random() < cancel_prob
            row = dict(zip(FIELDS, (f"O{len(rows)+1:07}", day.isoformat(), minute,
                 f"C{rng.choices(range(1600), weights=customer_weights)[0]:04}", rid, zone, cuisine,
                 dist, "" if rng.random() < .035 else int(rainy), queue, couriers, items,
                 subtotal, discount, fee, promise, "cancelled" if canceled else "delivered",
                 "" if canceled else prep, "" if canceled else travel)))
            rows.append(row)
    original = len(rows)
    rows += [dict(rows[i]) for i in range(0, original, 503)]
    for i in range(7):
        rows.append(dict(rows[i], order_id=f"BAD{i}", discount_cents=-1))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"generated_unique": original, "duplicate_rows": len(rows)-original-7, "invalid_rows": 7}
