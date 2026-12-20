WITH counts AS (
 SELECT customer_id,COUNT(*) AS n FROM order_mart WHERE status='delivered'
 AND day BETWEEN :start AND :end AND (:zone='All' OR zone=:zone) GROUP BY customer_id
)
SELECT CASE WHEN n=1 THEN '1' WHEN n<=3 THEN '2-3' ELSE '4+' END AS frequency_band,
 COUNT(*) AS customers,SUM(n) AS delivered_orders FROM counts
GROUP BY CASE WHEN n=1 THEN '1' WHEN n<=3 THEN '2-3' ELSE '4+' END ORDER BY frequency_band;
