-- 1) Monthly flight counts by year-month and airline (top airlines)
SELECT
  d.year,
  d.month,
  a.airline_code,
  a.airline_name,
  COUNT(*) AS flights,
  ROUND(100.0 * AVG(CASE WHEN f.dep_delay_minutes <= 15 THEN 1 ELSE 0 END),2) AS on_time_pct,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay_mins,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay_mins
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY d.year, d.month, a.airline_code, a.airline_name
ORDER BY d.year DESC, d.month DESC, flights DESC
LIMIT 200;

-- 2) Yearly cancellation rate by airline
SELECT
  d.year,
  a.airline_code,
  a.airline_name,
  COUNT(*) AS total_flights,
  SUM(CASE WHEN f.cancelled_flag THEN 1 ELSE 0 END) AS cancelled,
  ROUND(100.0 * SUM(CASE WHEN f.cancelled_flag THEN 1 ELSE 0 END) / NULLIF(COUNT(*),0),2) AS cancellation_pct
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY d.year, a.airline_code, a.airline_name
ORDER BY d.year DESC, cancellation_pct DESC
LIMIT 80;

-- 3) Top 10 busiest origin-destination routes of all time
SELECT
  ao.airport_code AS origin,
  ad.airport_code AS dest,
  COUNT(*) AS flights,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay
FROM dw.fact_flights f
JOIN dw.dim_airport ao ON ao.airport_key = f.origin_airport_key
JOIN dw.dim_airport ad ON ad.airport_key = f.dest_airport_key
GROUP BY origin, dest
ORDER BY flights DESC
LIMIT 10;

-- 4) Delay cause breakdown, in total minutes, by year
SELECT
  d.year,
  SUM(f.delay_carrier_min)   AS carrier_min,
  SUM(f.delay_weather_min)   AS weather_min,
  SUM(f.delay_nas_min)       AS nas_min,
  SUM(f.delay_security_min)  AS security_min,
  SUM(f.delay_late_ac_min)   AS late_ac_min
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
GROUP BY d.year
ORDER BY d.year DESC;

-- 5) Average delay distribution by airport (top 10 airports by flight count)
WITH airport_counts AS (
  SELECT ao.airport_key, ao.airport_code, COUNT(*) AS cnt
  FROM dw.fact_flights f
  JOIN dw.dim_airport ao ON ao.airport_key = f.origin_airport_key
  GROUP BY ao.airport_key, ao.airport_code
)
SELECT
  ac.airport_code,
  ac.cnt AS flights,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay
FROM dw.fact_flights f
JOIN airport_counts ac ON ac.airport_key = f.origin_airport_key
GROUP BY ac.airport_code, ac.cnt
ORDER BY ac.cnt DESC
LIMIT 10;

-- 6) Percent on-time by airline for most recent year
SELECT
  a.airline_code,
  a.airline_name,
  ROUND(100.0 * AVG(CASE WHEN f.dep_delay_minutes <= 15 THEN 1 ELSE 0 END),2) AS on_time_pct,
  COUNT(*) AS flights
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
JOIN dw.dim_date d ON d.date_key = f.date_key
WHERE d.year = (SELECT MAX(year) FROM dw.dim_date)
GROUP BY a.airline_code, a.airline_name
ORDER BY on_time_pct DESC
