SELECT COUNT(*) AS orders,
 SUM(CASE WHEN status='delivered' THEN 1 ELSE 0 END) AS delivered,
 SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) AS cancelled,
 AVG(CASE WHEN status='cancelled' THEN 1.0 ELSE 0.0 END) AS cancellation_rate,
 AVG(1.0*late) AS late_rate_delivered,
 AVG(1.0*duration_min) AS mean_delivery_min,
 SUM(net_order_cents) AS net_order_cents,
 AVG(CASE WHEN status='delivered' THEN 1.0*net_order_cents END) AS delivered_aov_cents
FROM order_mart
WHERE day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone);
