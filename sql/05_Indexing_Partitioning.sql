-- Dropping only existing indexes related to comparison
DROP INDEX IF EXISTS dw.idx_fact_datekey;

-- Baseline Queries without Indexes
-- 1. Daily filter by full_date
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01';

-- 2. Monthly range
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date BETWEEN DATE '2023-01-01' AND DATE '2023-01-31';

-- 3. Cancelled flights
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM dw.fact_flights
WHERE cancelled_flag = TRUE;

-- 4. Cancelled flights for specific airline
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM dw.fact_flights
WHERE cancelled_flag = TRUE AND airline_key = 8;

-- 5. Date + Airline filter
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01' AND f.airline_key = 8;

-- 6. Joining with airline dimension
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01';


-- After Indexing
-- Creating B-Tree index on date_key
CREATE INDEX idx_fact_datekey ON dw.fact_flights(date_key);

-- Running daily filter and monthly range queries again
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01';

EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date BETWEEN DATE '2023-01-01' AND DATE '2023-01-31';

-- Creating Boolean index on cancelled_flag
CREATE INDEX idx_fact_cancelled_flag ON dw.fact_flights(cancelled_flag);

-- Run cancelled-only queries again
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM dw.fact_flights
WHERE cancelled_flag = TRUE;

EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM dw.fact_flights
WHERE cancelled_flag = TRUE AND airline_key = 8;

-- Creating Composite index (date_key, airline_key)
CREATE INDEX idx_fact_year_airline ON dw.fact_flights(date_key, airline_key);

-- Running multi-column and join queries again
EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01' AND f.airline_key = 8;

EXPLAIN (ANALYZE, BUFFERS)
SELECT f.*
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
JOIN dw.dim_date d ON f.date_key = d.date_key
WHERE d.full_date = DATE '2023-01-01';

-- Materialized View
CREATE MATERIALIZED VIEW dw.mv_monthly_airline_perf AS
SELECT
  d.year,
  d.month,
  a.airline_key,
  COUNT(*) AS total_flights,
  AVG(f.dep_delay_minutes) AS avg_dep_delay
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY d.year, d.month, a.airline_key;

REFRESH MATERIALIZED VIEW dw.mv_monthly_airline_perf;

SELECT *
FROM pg_matviews
WHERE matviewname = 'mv_monthly_airline_perf';

SELECT *
FROM information_schema.tables
WHERE table_schema = 'dw'
AND table_name = 'mv_monthly_airline_perf';

-- Since powerbi only read the metadata of the information schema and the materialized view is in pg_matviews so 
-- the navigator never reads the materialized view therefore creating a table instead of matierialized view
CREATE TABLE dw.mv_monthly_airline_perf_tbl AS
SELECT *
FROM dw.mv_monthly_airline_perf;

-- Before MV
EXPLAIN ANALYZE
SELECT
  d.year,
  d.month,
  a.airline_key,
  COUNT(*) AS total_flights,
  AVG(f.dep_delay_minutes) AS avg_dep_delay
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
WHERE d.year = 2023
GROUP BY d.year, d.month, a.airline_key;

-- After MV
EXPLAIN ANALYZE
SELECT *
FROM dw.mv_monthly_airline_perf
WHERE year = 2023;

--  Performance Optimization
WITH timings AS (
    VALUES
    ('Daily filter', 0.259, 0.115),
    ('Monthly range', 171.1, 139.612),
    ('Cancelled flights', 44.134, 4.309),
    ('Cancelled flights + airline', 11.703, 4.308),
    ('Date + Airline filter', 14.061, 0.111),
    ('Join with airline dimension', 134.473, 0.535),
    ('MV monthly airline', 108.215, 0.193)
)
SELECT 
    query_name,
    before_time AS before_sec,
    after_time AS after_sec,
    ROUND((before_time - after_time) * 100.0 / before_time, 2) AS pct_improvement
FROM timings AS t(query_name, before_time, after_time);