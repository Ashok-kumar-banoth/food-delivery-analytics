SELECT day,COUNT(*) AS orders,AVG(1.0*late) AS late_rate_delivered,SUM(net_order_cents) AS net_order_cents
FROM order_mart WHERE day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone)
GROUP BY day ORDER BY day;
