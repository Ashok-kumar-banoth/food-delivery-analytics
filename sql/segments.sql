SELECT zone, peak, COUNT(*) AS orders, SUM(CASE WHEN status='delivered' THEN 1 ELSE 0 END) AS delivered,
 AVG(1.0*late) AS late_rate_delivered, AVG(1.0*duration_min) AS mean_delivery_min,
 AVG(1.0*prep_min) AS mean_prep_min, AVG(1.0*travel_min) AS mean_travel_min,
 SUM(net_order_cents) AS net_order_cents
FROM order_mart WHERE day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone)
GROUP BY zone,peak ORDER BY zone,peak;
