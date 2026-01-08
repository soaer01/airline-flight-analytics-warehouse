DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;

DROP TABLE IF EXISTS dw.dim_date CASCADE;
CREATE TABLE dw.dim_date (
    date_key      BIGSERIAL PRIMARY KEY,
    full_date     DATE UNIQUE NOT NULL,
    day           INT,
    month         INT,
    quarter       INT,
    year          INT,
    day_of_week   TEXT
);
CREATE INDEX idx_dim_date_full_date ON dw.dim_date(full_date);

DROP TABLE IF EXISTS dw.dim_airline CASCADE;
CREATE TABLE dw.dim_airline (
    airline_key   BIGSERIAL PRIMARY KEY,
    airline_code  TEXT UNIQUE NOT NULL,
    airline_name  TEXT
);
CREATE INDEX idx_dim_airline_code ON dw.dim_airline(airline_code);

DROP TABLE IF EXISTS dw.dim_airport CASCADE;
CREATE TABLE dw.dim_airport (
    airport_key   BIGSERIAL PRIMARY KEY,
    airport_code  TEXT UNIQUE NOT NULL,
    airport_name  TEXT,
    city          TEXT,
    state_region  TEXT,
    country       TEXT
);
CREATE INDEX idx_dim_airport_code ON dw.dim_airport(airport_code);

DROP TABLE IF EXISTS dw.dim_cancellation_reason CASCADE;
CREATE TABLE dw.dim_cancellation_reason (
    cancellation_reason_key BIGSERIAL PRIMARY KEY,
    code        TEXT UNIQUE,
    description TEXT
);

INSERT INTO dw.dim_cancellation_reason (code, description)
VALUES
  ('A', 'Carrier'),
  ('B', 'Weather'),
  ('C', 'National Air System (NAS)'),
  ('D', 'Security')
ON CONFLICT (code) DO NOTHING;


DROP TABLE IF EXISTS dw.fact_flights CASCADE;
CREATE TABLE dw.fact_flights (
    fact_flight_key     BIGSERIAL PRIMARY KEY,
    date_key            BIGINT NOT NULL REFERENCES dw.dim_date(date_key),
    airline_key         BIGINT NOT NULL REFERENCES dw.dim_airline(airline_key),
    origin_airport_key  BIGINT NOT NULL REFERENCES dw.dim_airport(airport_key),
    dest_airport_key    BIGINT NOT NULL REFERENCES dw.dim_airport(airport_key),
    cancellation_reason_key BIGINT NULL REFERENCES dw.dim_cancellation_reason(cancellation_reason_key),
    dep_delay_minutes   NUMERIC,
    arr_delay_minutes   NUMERIC,
    cancelled_flag      BOOLEAN,
    diverted_flag       BOOLEAN,
    distance_miles      NUMERIC,
    delay_carrier_min   NUMERIC,
    delay_weather_min   NUMERIC,
    delay_nas_min       NUMERIC,
    delay_security_min  NUMERIC,
    delay_late_ac_min   NUMERIC
);

DROP INDEX IF EXISTS idx_fact_datekey;
CREATE INDEX idx_fact_datekey ON dw.fact_flights(date_key);
CREATE INDEX idx_fact_airlinekey ON dw.fact_flights(airline_key);
CREATE INDEX idx_fact_origin ON dw.fact_flights(origin_airport_key);
CREATE INDEX idx_fact_dest ON dw.fact_flights(dest_airport_key);
