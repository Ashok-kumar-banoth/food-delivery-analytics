SELECT month,COUNT(*) AS orders,
 SUM(CASE WHEN status='delivered' THEN subtotal_cents ELSE 0 END) AS gross_food_cents,
 SUM(CASE WHEN status='delivered' THEN discount_cents ELSE 0 END) AS discount_cents,
 SUM(CASE WHEN status='delivered' THEN delivery_fee_cents ELSE 0 END) AS fee_cents,
 SUM(net_order_cents) AS net_order_cents
FROM order_mart WHERE day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone)
GROUP BY month ORDER BY month;
