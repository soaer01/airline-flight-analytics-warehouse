-- 1) Hash Join
SET LOCAL enable_hashjoin = on;
SET LOCAL enable_mergejoin = on;
SET LOCAL enable_nestloop = on;

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT a.airline_code, COUNT(*) AS flights, ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY a.airline_code
ORDER BY flights DESC
LIMIT 20;

-- 2) (Forcing) Sort-Merge Join
SET LOCAL enable_hashjoin = off;
SET LOCAL enable_mergejoin = on;
SET LOCAL enable_nestloop = off;

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT a.airline_code, COUNT(*) AS flights, ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY a.airline_code
ORDER BY flights DESC
LIMIT 20;

-- 3) (Forcing) Nested Loop Join
SET LOCAL enable_hashjoin = off;
SET LOCAL enable_mergejoin = off;
SET LOCAL enable_nestloop = on;

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT a.airline_code, COUNT(*) AS flights, ROUND(AVG(f.dep_delay_minutes)::numeric,2) AS avg_dep_delay
FROM dw.fact_flights f
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
GROUP BY a.airline_code
ORDER BY flights DESC
LIMIT 20;

-- DSS vs OLTP comparison
-- OLTP example (short lookup): finding one flight by fact primary key
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT *
FROM dw.fact_flights
WHERE fact_flight_key = 100;

-- DSS example (long-running aggregation): monthly flights per airline for a recent year
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT d.year, d.month, a.airline_code, COUNT(*) AS flights
FROM dw.fact_flights f
JOIN dw.dim_date d ON d.date_key = f.date_key
JOIN dw.dim_airline a ON a.airline_key = f.airline_key
WHERE d.year = (SELECT MAX(year) FROM dw.dim_date)
GROUP BY d.year, d.month, a.airline_code
ORDER BY d.month, flights DESC;
