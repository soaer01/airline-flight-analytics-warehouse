BEGIN;

DROP SCHEMA IF EXISTS staging CASCADE;
CREATE SCHEMA staging;

DROP TABLE IF EXISTS staging.raw_flights;
CREATE TABLE staging.raw_flights (
    fl_date DATE,
    airline TEXT,
    airline_dot TEXT,
    airline_code TEXT,
    dot_code INT,
    fl_number INT,
    origin TEXT,
    origin_city TEXT,
    dest TEXT,
    dest_city TEXT,
    crs_dep_time INT,
    dep_time FLOAT,
    dep_delay FLOAT,
    arr_time FLOAT,
    arr_delay FLOAT,
    cancelled FLOAT,
    cancellation_code TEXT,
    diverted FLOAT,
    crs_elapsed_time FLOAT,
    elapsed_time FLOAT,
    air_time FLOAT,
    distance FLOAT,
    delay_due_carrier FLOAT,
    delay_due_weather FLOAT,
    delay_due_nas FLOAT,
    delay_due_security FLOAT,
    delay_due_late_aircraft FLOAT
);

COMMIT;

BEGIN;

INSERT INTO dw.dim_date (full_date, day, month, quarter, year, day_of_week)
SELECT DISTINCT
    fl_date AS full_date,
    EXTRACT(DAY FROM fl_date)::INT AS day,
    EXTRACT(MONTH FROM fl_date)::INT AS month,
    EXTRACT(QUARTER FROM fl_date)::INT AS quarter,
    EXTRACT(YEAR FROM fl_date)::INT AS year,
    TO_CHAR(fl_date, 'FMDay') AS day_of_week
FROM staging.raw_flights
WHERE fl_date IS NOT NULL
ON CONFLICT (full_date) DO NOTHING;

INSERT INTO dw.dim_airline (airline_code, airline_name)
SELECT DISTINCT
    COALESCE(NULLIF(TRIM(airline_code),''), TRIM(airline)) AS airline_code,
    TRIM(airline) AS airline_name
FROM staging.raw_flights
WHERE COALESCE(NULLIF(airline_code,''), airline) IS NOT NULL
ON CONFLICT (airline_code) DO NOTHING;

INSERT INTO dw.dim_airport (airport_code, airport_name, city)
SELECT DISTINCT
    origin AS airport_code,
    origin_city AS airport_name,
    origin_city AS city
FROM staging.raw_flights
WHERE origin IS NOT NULL
ON CONFLICT (airport_code) DO NOTHING;

INSERT INTO dw.dim_airport (airport_code, airport_name, city)
SELECT DISTINCT
    dest AS airport_code,
    dest_city AS airport_name,
    dest_city AS city
FROM staging.raw_flights
WHERE dest IS NOT NULL
ON CONFLICT (airport_code) DO NOTHING;

INSERT INTO dw.dim_cancellation_reason (code, description)
VALUES
  ('A', 'Carrier'),
  ('B', 'Weather'),
  ('C', 'NAS'),
  ('D', 'Security')
ON CONFLICT (code) DO NOTHING;

COMMIT;

BEGIN;

INSERT INTO dw.fact_flights (
    date_key, airline_key, origin_airport_key, dest_airport_key,
    dep_delay_minutes, arr_delay_minutes, cancelled_flag, diverted_flag,
    distance_miles, delay_carrier_min, delay_weather_min, delay_nas_min,
    delay_security_min, delay_late_ac_min, cancellation_reason_key
)
SELECT
    d.date_key,
    a.airline_key,
    ao.airport_key AS origin_airport_key,
    ad.airport_key AS dest_airport_key,

    COALESCE(r.dep_delay,0) AS dep_delay_minutes,
    COALESCE(r.arr_delay,0) AS arr_delay_minutes,
    (r.cancelled = 1) AS cancelled_flag,
    (r.diverted = 1) AS diverted_flag,
    COALESCE(r.distance,0) AS distance_miles,
    COALESCE(r.delay_due_carrier,0) AS delay_carrier_min,
    COALESCE(r.delay_due_weather,0) AS delay_weather_min,
    COALESCE(r.delay_due_nas,0) AS delay_nas_min,
    COALESCE(r.delay_due_security,0) AS delay_security_min,
    COALESCE(r.delay_due_late_aircraft,0) AS delay_late_ac_min,
    cr.cancellation_reason_key
FROM (
    SELECT DISTINCT ON (
        fl_date, airline_code, fl_number, origin, dest
    ) *
    FROM staging.raw_flights
    WHERE fl_date IS NOT NULL
    ORDER BY fl_date, airline_code, fl_number, origin, dest
) AS r
LEFT JOIN dw.dim_date d
    ON d.full_date = r.fl_date
LEFT JOIN dw.dim_airline a
    ON a.airline_code = r.airline_code
LEFT JOIN dw.dim_airport ao
    ON ao.airport_code = r.origin
LEFT JOIN dw.dim_airport ad
    ON ad.airport_code = r.dest
LEFT JOIN dw.dim_cancellation_reason cr
    ON cr.code = r.cancellation_code
WHERE d.date_key IS NOT NULL
  AND a.airline_key IS NOT NULL
  AND ao.airport_key IS NOT NULL
  AND ad.airport_key IS NOT NULL;

COMMIT;


-- Validation Queries
-- Total records
SELECT COUNT(*) FROM dw.fact_flights;

-- Avg delays
SELECT ROUND(AVG(dep_delay_minutes),2) AS avg_dep_delay,
       ROUND(AVG(arr_delay_minutes),2) AS avg_arr_delay
FROM dw.fact_flights;

-- On-time percentage
SELECT ROUND(100.0 * AVG(CASE WHEN dep_delay_minutes <= 15 THEN 1 ELSE 0 END),2) AS on_time_pct FROM dw.fact_flights;

-- Cancellation rate
SELECT ROUND(100.0 * AVG(cancelled_flag::INT),2) AS cancellation_pct FROM dw.fact_flights;

-- Diversion rate
SELECT ROUND(100.0 * AVG(diverted_flag::INT),2) AS diversion_pct FROM dw.fact_flights;

-- Delay cause distribution
SELECT
  SUM(delay_carrier_min) AS carrier,
  SUM(delay_weather_min) AS weather,
  SUM(delay_nas_min) AS nas,
  SUM(delay_security_min) AS security,
  SUM(delay_late_ac_min) AS late_aircraft
FROM dw.fact_flights;

-- Busiest routes
SELECT ao.airport_code AS origin, ad.airport_code AS dest, COUNT(*) AS total
FROM dw.fact_flights f
JOIN dw.dim_airport ao ON ao.airport_key = f.origin_airport_key
JOIN dw.dim_airport ad ON ad.airport_key = f.dest_airport_key
GROUP BY origin, dest ORDER BY total DESC LIMIT 10;

