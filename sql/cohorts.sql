-- First observed delivered order (not acquisition). Fixed 30-day repeat window, mature cohorts only.
WITH firsts AS (
 SELECT customer_id,MIN(day) AS first_day FROM order_mart WHERE status='delivered' GROUP BY customer_id
), eligible AS (
 SELECT f.customer_id,f.first_day, CASE WHEN EXISTS (
   SELECT 1 FROM order_mart o WHERE o.customer_id=f.customer_id AND o.status='delivered'
   AND o.day > f.first_day AND o.day <= date(f.first_day,'+30 days')
 ) THEN 1 ELSE 0 END AS repeated
 FROM firsts f WHERE date(f.first_day,'+30 days') <= :end
)
SELECT substr(first_day,1,7) AS cohort,COUNT(*) AS eligible_customers,SUM(repeated) AS repeat_customers,
 AVG(1.0*repeated) AS repeat_30d FROM eligible GROUP BY substr(first_day,1,7) ORDER BY cohort;
