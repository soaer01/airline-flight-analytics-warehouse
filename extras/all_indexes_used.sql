CREATE INDEX idx_dim_date_full_date ON dw.dim_date(full_date);
CREATE INDEX idx_dim_airline_code ON dw.dim_airline(airline_code);
CREATE INDEX idx_dim_airport_code ON dw.dim_airport(airport_code);
CREATE INDEX idx_fact_datekey ON dw.fact_flights(date_key);
CREATE INDEX idx_fact_airlinekey ON dw.fact_flights(airline_key);
CREATE INDEX idx_fact_origin ON dw.fact_flights(origin_airport_key);
CREATE INDEX idx_fact_dest ON dw.fact_flights(dest_airport_key);


CREATE INDEX IF NOT EXISTS idx_molap_month_airline_ym ON dw.molap_month_airline(year, month);
CREATE INDEX IF NOT EXISTS idx_molap_month_airline_airline ON dw.molap_month_airline(airline_key);
CREATE INDEX IF NOT EXISTS idx_molap_month_route_ym ON dw.molap_month_route(year, month);
CREATE INDEX IF NOT EXISTS idx_molap_month_route_route ON dw.molap_month_route(origin_key, dest_key);
CREATE INDEX IF NOT EXISTS idx_molap_month_cxl_ym ON dw.molap_month_cancellation(year, month);

--------------------------------------------------

-- dw.dim_date
DROP INDEX IF EXISTS idx_dim_date_full_date;

-- dw.dim_airline
DROP INDEX IF EXISTS idx_dim_airline_code;

-- dw.dim_airport
DROP INDEX IF EXISTS idx_dim_airport_code;


-- FACT TABLE INDEXES

DROP INDEX IF EXISTS idx_fact_datekey;
DROP INDEX IF EXISTS idx_fact_airlinekey;
DROP INDEX IF EXISTS idx_fact_origin;
DROP INDEX IF EXISTS idx_fact_dest;


-- MOLAP TABLE INDEXES

-- dw.molap_month_airline
DROP INDEX IF EXISTS idx_molap_month_airline_ym;
DROP INDEX IF EXISTS idx_molap_month_airline_airline;

-- dw.molap_month_route
DROP INDEX IF EXISTS idx_molap_month_route_ym;
DROP INDEX IF EXISTS idx_molap_month_route_route;

-- dw.molap_month_cancellation
DROP INDEX IF EXISTS idx_molap_month_cxl_ym;

-----------------------------------------------------------

