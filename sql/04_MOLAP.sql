-- 1) Flights per month per airline (monthly summary)
DROP TABLE IF EXISTS dw.molap_month_airline CASCADE;
CREATE TABLE dw.molap_month_airline AS
SELECT
  d.year,
  d.month,
  a.airline_key,
  a.airline_code,
  a.airline_name,
  COUNT(*) AS flights,
  SUM(CASE WHEN f.cancelled_flag THEN 1 ELSE 0 END) AS cancelled_count,
  ROUND(100.0 * AVG(CASE WHEN f.dep_delay_minutes <= 15 THEN 1 ELSE 0 END),2) AS on_time_pct,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY d.year, d.month, a.airline_key, a.airline_code, a.airline_name;

CREATE INDEX IF NOT EXISTS idx_molap_month_airline_ym ON dw.molap_month_airline(year, month);
CREATE INDEX IF NOT EXISTS idx_molap_month_airline_airline ON dw.molap_month_airline(airline_key);

-- 2) Route monthly summary (origin-dest)
DROP TABLE IF EXISTS dw.molap_month_route CASCADE;
CREATE TABLE dw.molap_month_route AS
SELECT
  d.year,
  d.month,
  ao.airport_key AS origin_key,
  ao.airport_code AS origin_code,
  ad.airport_key AS dest_key,
  ad.airport_code AS dest_code,
  COUNT(*) AS flights,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airport ao ON ao.airport_key = f.origin_airport_key
JOIN dw.dim_airport ad ON ad.airport_key = f.dest_airport_key
GROUP BY d.year, d.month, ao.airport_key, ao.airport_code, ad.airport_key, ad.airport_code;

CREATE INDEX IF NOT EXISTS idx_molap_month_route_ym ON dw.molap_month_route(year, month);
CREATE INDEX IF NOT EXISTS idx_molap_month_route_route ON dw.molap_month_route(origin_key, dest_key);

-- 3) Monthly cancellation reason totals
DROP TABLE IF EXISTS dw.molap_month_cancellation CASCADE;
CREATE TABLE dw.molap_month_cancellation AS
SELECT
  d.year,
  d.month,
  cr.cancellation_reason_key,
  cr.code,
  cr.description,
  COUNT(*) AS cancelled_count
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_cancellation_reason cr ON cr.cancellation_reason_key = f.cancellation_reason_key
WHERE f.cancelled_flag = true
GROUP BY d.year, d.month, cr.cancellation_reason_key, cr.code, cr.description;

CREATE INDEX IF NOT EXISTS idx_molap_month_cxl_ym ON dw.molap_month_cancellation(year, month);


-- Truncate and Insert pattern for refresh
-- Refresh script for molap_month_airline:
TRUNCATE TABLE dw.molap_month_airline;
INSERT INTO dw.molap_month_airline
SELECT
  d.year,
  d.month,
  a.airline_key,
  a.airline_code,
  a.airline_name,
  COUNT(*) AS flights,
  SUM(CASE WHEN f.cancelled_flag THEN 1 ELSE 0 END) AS cancelled_count,
  ROUND(100.0 * AVG(CASE WHEN f.dep_delay_minutes <= 15 THEN 1 ELSE 0 END),2) AS on_time_pct,
  ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay,
  ROUND(AVG(f.arr_delay_minutes)::numeric,2) AS avg_arr_delay
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY d.year, d.month, a.airline_key, a.airline_code, a.airline_name;


-- Verification query: comparing MOLAP vs equivalent OLAP
-- Comparing monthly flights for a sample year-month between OLAP and MOLAP
WITH olap AS (
  SELECT d.year, d.month, a.airline_code, COUNT(*) AS flights
  FROM dw.fact_flights f
  JOIN dw.dim_date d ON d.date_key = f.date_key
  JOIN dw.dim_airline a ON a.airline_key = f.airline_key
  GROUP BY d.year, d.month, a.airline_code
)
SELECT
  o.year, o.month, o.airline_code,
  o.flights AS olap_flights,
  m.flights AS molap_flights,
  (o.flights - m.flights) AS diff
FROM olap o
LEFT JOIN dw.molap_month_airline m
  ON m.year = o.year AND m.month = o.month AND m.airline_code = o.airline_code
ORDER BY o.year DESC, o.month DESC, diff DESC
LIMIT 200;
