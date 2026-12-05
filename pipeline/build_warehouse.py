"""Build the airline star schema in DuckDB, validate it, and export the dashboard data.

This is a portable re-run of the PostgreSQL scripts in ../sql (same staging table, same
dimensions, same DISTINCT ON de-duplication and key lookups), so the warehouse and the web
dashboard can be rebuilt on any machine with one command:

    pip install -r requirements.txt
    python pipeline/build_warehouse.py                      # 15,000-row demo CSV
    python pipeline/build_warehouse.py data/flights_sample_300k.parquet

Outputs
    warehouse/airline_dw.duckdb      staging.raw_flights, dw.dim_*, dw.fact_flights
    docs/data/dashboard.json         pre-aggregated marts read by docs/index.html
    docs/data/quality.json           row counts and validation results for this build

On-time definition. The original Power BI measure counted a flight as on time when its
departure delay was 15 minutes or less, and the ETL replaced missing delays with 0, so
cancelled flights were counted as on time. This build uses the U.S. DOT definition instead:
a flight is on time when it arrives within 15 minutes of schedule, measured over flights that
operated (not cancelled and not diverted).
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "reduced_flights_dataset_sample.csv"
DB = ROOT / "warehouse" / "airline_dw.duckdb"
OUT = ROOT / "docs" / "data"
AIRPORT_REF = ROOT / "data" / "reference" / "airport_coordinates.csv"  # OurAirports, see data/reference/README.md

RAW_COLUMNS = """
    fl_date DATE, airline TEXT, airline_dot TEXT, airline_code TEXT, dot_code INT, fl_number INT,
    origin TEXT, origin_city TEXT, dest TEXT, dest_city TEXT, crs_dep_time INT, dep_time DOUBLE,
    dep_delay DOUBLE, arr_time DOUBLE, arr_delay DOUBLE, cancelled DOUBLE, cancellation_code TEXT,
    diverted DOUBLE, crs_elapsed_time DOUBLE, elapsed_time DOUBLE, air_time DOUBLE, distance DOUBLE,
    delay_due_carrier DOUBLE, delay_due_weather DOUBLE, delay_due_nas DOUBLE,
    delay_due_security DOUBLE, delay_due_late_aircraft DOUBLE
"""


def enrich_airports(con):
    """Add name, state and coordinates from the OurAirports extract, when it is present."""
    if not AIRPORT_REF.exists():
        return
    ref = AIRPORT_REF.as_posix()
    con.execute(f"""
        ALTER TABLE dw.dim_airport ADD COLUMN airport_name TEXT;
        ALTER TABLE dw.dim_airport ADD COLUMN state TEXT;
        ALTER TABLE dw.dim_airport ADD COLUMN latitude DOUBLE;
        ALTER TABLE dw.dim_airport ADD COLUMN longitude DOUBLE;
        ALTER TABLE dw.dim_airport ADD COLUMN elevation_ft INTEGER;
        UPDATE dw.dim_airport a SET airport_name = r.airport_name, state = r.state, latitude = r.latitude,
               longitude = r.longitude, elevation_ft = r.elevation_ft
        FROM read_csv('{ref}', header=true) r WHERE r.airport_code = a.airport_code;""")


def build(con):
    src = str(SOURCE).replace("\\", "/")
    reader = f"read_parquet('{src}')" if SOURCE.suffix == ".parquet" else f"read_csv_auto('{src}', header=true)"
    con.execute("CREATE SCHEMA staging; CREATE SCHEMA dw;")
    con.execute(f"CREATE TABLE staging.raw_flights ({RAW_COLUMNS})")
    con.execute(f"INSERT INTO staging.raw_flights SELECT * FROM {reader}")

    con.execute("""
        CREATE TABLE dw.dim_date AS
        SELECT row_number() OVER (ORDER BY full_date) AS date_key, full_date,
               day(full_date) AS day, month(full_date) AS month, quarter(full_date) AS quarter,
               year(full_date) AS year, dayname(full_date) AS day_of_week,
               isodow(full_date) AS iso_dow
        FROM (SELECT DISTINCT fl_date AS full_date FROM staging.raw_flights WHERE fl_date IS NOT NULL);

        CREATE TABLE dw.dim_airline AS
        SELECT row_number() OVER (ORDER BY airline_code) AS airline_key, airline_code, airline_name
        FROM (SELECT COALESCE(NULLIF(TRIM(airline_code), ''), TRIM(airline)) AS airline_code,
                     any_value(TRIM(airline)) AS airline_name
              FROM staging.raw_flights GROUP BY 1);

        CREATE TABLE dw.dim_airport AS
        SELECT row_number() OVER (ORDER BY airport_code) AS airport_key, airport_code, city
        FROM (SELECT airport_code, any_value(city) AS city FROM (
                SELECT origin AS airport_code, origin_city AS city FROM staging.raw_flights
                UNION ALL SELECT dest, dest_city FROM staging.raw_flights)
              WHERE airport_code IS NOT NULL GROUP BY 1);

        CREATE TABLE dw.dim_route AS
        SELECT row_number() OVER (ORDER BY origin, dest) AS route_key, origin AS origin_code, dest AS dest_code,
               origin || '-' || dest AS route, round(median(distance)) AS distance_miles,
               CASE WHEN median(distance) < 500 THEN '1 Short (<500 mi)'
                    WHEN median(distance) < 1500 THEN '2 Medium (500-1,499 mi)'
                    ELSE '3 Long (1,500+ mi)' END AS distance_band
        FROM staging.raw_flights WHERE origin IS NOT NULL AND dest IS NOT NULL GROUP BY origin, dest;

        CREATE TABLE dw.dim_cancellation_reason AS
        SELECT * FROM (VALUES (1, 'A', 'Carrier'), (2, 'B', 'Weather'), (3, 'C', 'National Air System'),
                              (4, 'D', 'Security')) t(cancellation_reason_key, code, description);

        CREATE TABLE dw.fact_flights AS
        WITH r AS (
            SELECT DISTINCT ON (fl_date, airline_code, fl_number, origin, dest) *
            FROM staging.raw_flights WHERE fl_date IS NOT NULL
            ORDER BY fl_date, airline_code, fl_number, origin, dest)
        SELECT row_number() OVER () AS fact_flight_key, d.date_key, a.airline_key,
               ao.airport_key AS origin_airport_key, ad.airport_key AS dest_airport_key,
               cr.cancellation_reason_key, r.fl_number AS flight_number,
               r.crs_dep_time // 100 AS sched_dep_hour,
               r.dep_delay AS dep_delay_minutes, r.arr_delay AS arr_delay_minutes,
               r.cancelled = 1 AS cancelled_flag, r.diverted = 1 AS diverted_flag,
               r.distance AS distance_miles, rt.route_key,
               r.crs_elapsed_time AS sched_block_min, r.elapsed_time AS actual_block_min, r.air_time AS air_time_min,
               COALESCE(r.delay_due_carrier, 0) AS delay_carrier_min,
               COALESCE(r.delay_due_weather, 0) AS delay_weather_min,
               COALESCE(r.delay_due_nas, 0) AS delay_nas_min,
               COALESCE(r.delay_due_security, 0) AS delay_security_min,
               COALESCE(r.delay_due_late_aircraft, 0) AS delay_late_ac_min
        FROM r
        JOIN dw.dim_date d ON d.full_date = r.fl_date
        JOIN dw.dim_airline a ON a.airline_code = r.airline_code
        JOIN dw.dim_airport ao ON ao.airport_code = r.origin
        JOIN dw.dim_airport ad ON ad.airport_code = r.dest
        JOIN dw.dim_route rt ON rt.origin_code = r.origin AND rt.dest_code = r.dest
        LEFT JOIN dw.dim_cancellation_reason cr ON cr.code = r.cancellation_code;

        CREATE VIEW dw.v_flights AS
        SELECT f.*, d.full_date, d.year, d.month, d.iso_dow, a.airline_code, a.airline_name,
               ao.airport_code AS origin, ao.city AS origin_city, ad.airport_code AS dest,
               cr.code AS cancellation_code,
               NOT f.cancelled_flag AND NOT f.diverted_flag AS operated,
               NOT f.cancelled_flag AND NOT f.diverted_flag AND f.arr_delay_minutes <= 15 AS on_time
        FROM dw.fact_flights f
        JOIN dw.dim_date d USING (date_key) JOIN dw.dim_airline a USING (airline_key)
        JOIN dw.dim_airport ao ON ao.airport_key = f.origin_airport_key
        JOIN dw.dim_airport ad ON ad.airport_key = f.dest_airport_key
        LEFT JOIN dw.dim_cancellation_reason cr USING (cancellation_reason_key);
    """)
    enrich_airports(con)


def checks(con):
    q = lambda sql: con.execute(sql).fetchone()[0]
    staged = q("SELECT count(*) FROM staging.raw_flights")
    distinct = q("SELECT count(*) FROM (SELECT DISTINCT fl_date, airline_code, fl_number, origin, dest FROM staging.raw_flights WHERE fl_date IS NOT NULL)")
    fact = q("SELECT count(*) FROM dw.fact_flights")
    results = [
        ("Every de-duplicated staging row reaches the fact table", fact == distinct, f"{fact:,} of {distinct:,}"),
        ("No fact row has a missing dimension key",
         q("SELECT count(*) FROM dw.fact_flights WHERE date_key IS NULL OR airline_key IS NULL OR origin_airport_key IS NULL OR dest_airport_key IS NULL") == 0, "0 found"),
        ("Fact grain is unique (date, airline, flight number, route)",
         q("SELECT count(*) - count(DISTINCT (date_key, airline_key, flight_number, origin_airport_key, dest_airport_key)) FROM dw.fact_flights") == 0,
         f"{staged - distinct:,} duplicates removed"),
        ("Every cancelled flight has a cancellation reason",
         q("SELECT count(*) FROM dw.fact_flights WHERE cancelled_flag AND cancellation_reason_key IS NULL") == 0,
         f"{q('SELECT count(*) FROM dw.fact_flights WHERE cancelled_flag'):,} cancelled"),
        ("Operated flights have an arrival delay",
         q("SELECT count(*) FROM dw.v_flights WHERE operated AND arr_delay_minutes IS NULL") == 0, "needed for on-time rate"),
        ("Delay-cause minutes are never negative",
         q("SELECT count(*) FROM dw.fact_flights WHERE least(delay_carrier_min, delay_weather_min, delay_nas_min, delay_security_min, delay_late_ac_min) < 0") == 0, ""),
        ("Flight dates fall in 2019-2023",
         q("SELECT count(*) FROM dw.dim_date WHERE year NOT BETWEEN 2019 AND 2023") == 0,
         f"{q('SELECT min(full_date) FROM dw.dim_date')} to {q('SELECT max(full_date) FROM dw.dim_date')}"),
    ]
    return {"staged_rows": staged, "duplicates_removed": staged - distinct, "fact_rows": fact,
            "airlines": q("SELECT count(*) FROM dw.dim_airline"), "airports": q("SELECT count(*) FROM dw.dim_airport"),
            "dates": q("SELECT count(*) FROM dw.dim_date"),
            "checks": [{"name": n, "passed": bool(p), "detail": d} for n, p, d in results]}


def rows(con, sql):
    cur = con.execute(sql)
    return {"columns": [c[0] for c in cur.description], "rows": [list(r) for r in cur.fetchall()]}


def marts(con):
    measures = """count(*) AS flights, sum(cancelled_flag::INT) AS cancelled, sum(diverted_flag::INT) AS diverted,
                  sum(operated::INT) AS operated, sum(on_time::INT) AS on_time,
                  round(sum(CASE WHEN operated THEN arr_delay_minutes END), 1) AS arr_delay_sum"""
    return {
        "airlines": rows(con, "SELECT airline_code, airline_name FROM dw.dim_airline ORDER BY airline_name"),
        # year x month x airline cube: every KPI, trend and airline chart is summed from it in the browser
        "cube": rows(con, f"""SELECT year, month, airline_code, {measures},
                  round(sum(delay_carrier_min)) AS carrier, round(sum(delay_weather_min)) AS weather,
                  round(sum(delay_nas_min)) AS nas, round(sum(delay_security_min)) AS security,
                  round(sum(delay_late_ac_min)) AS late_aircraft,
                  sum((cancellation_code = 'A')::INT) AS c_carrier, sum((cancellation_code = 'B')::INT) AS c_weather,
                  sum((cancellation_code = 'C')::INT) AS c_nas, sum((cancellation_code = 'D')::INT) AS c_security
                  FROM dw.v_flights GROUP BY ALL ORDER BY ALL"""),
        "airports": rows(con, f"""SELECT year, airline_code, origin, any_value(origin_city) AS city, {measures},
                  round(sum(CASE WHEN operated THEN dep_delay_minutes END), 1) AS dep_delay_sum
                  FROM dw.v_flights GROUP BY year, airline_code, origin ORDER BY ALL"""),
        "hours": rows(con, f"""SELECT year, airline_code, iso_dow, sched_dep_hour, sum(operated::INT) AS operated,
                  sum(on_time::INT) AS on_time FROM dw.v_flights GROUP BY ALL ORDER BY ALL"""),
    }


def export_powerbi(con):
    """Write the star schema as Parquet for the Power BI report (powerbi/AirlinePerformance.pbip)."""
    out = ROOT / "powerbi" / "data"
    out.mkdir(parents=True, exist_ok=True)
    for t in ["dim_date", "dim_airline", "dim_airport", "dim_route", "dim_cancellation_reason", "fact_flights"]:
        con.execute(f"COPY dw.{t} TO '{(out / (t + '.parquet')).as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY)")


def main():
    t0 = time.time()
    DB.parent.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = duckdb.connect(str(DB))
    build(con)
    quality = checks(con)
    quality.update(source=SOURCE.name, built_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                   seconds=round(time.time() - t0, 1))
    data = marts(con)
    data["quality"] = quality
    (OUT / "dashboard.json").write_text(json.dumps(data, separators=(",", ":"), default=str))
    (OUT / "quality.json").write_text(json.dumps(quality, indent=2, default=str))
    export_powerbi(con)
    con.close()
    failed = [c["name"] for c in quality["checks"] if not c["passed"]]
    print(f"{quality['fact_rows']:,} fact rows from {quality['staged_rows']:,} staged "
          f"({quality['duplicates_removed']:,} duplicates removed) in {quality['seconds']} s")
    for c in quality["checks"]:
        print(("PASS " if c["passed"] else "FAIL ") + c["name"], c["detail"])
    if failed:
        sys.exit(f"{len(failed)} check(s) failed")


if __name__ == "__main__":
    main()
