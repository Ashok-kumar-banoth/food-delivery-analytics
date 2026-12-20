SELECT restaurant_id,zone,cuisine,COUNT(*) AS orders,AVG(1.0*late) AS late_rate_delivered,
 AVG(1.0*prep_min) AS mean_prep_min,SUM(net_order_cents) AS net_order_cents
FROM order_mart WHERE day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone)
GROUP BY restaurant_id,zone,cuisine ORDER BY orders DESC,restaurant_id;
