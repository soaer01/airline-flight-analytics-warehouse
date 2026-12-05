# U.S. Airline Flight Performance Data Warehouse

A star-schema data warehouse for U.S. domestic flight data (January 2019 to August 2023), with an ETL in SQL, query-performance tuning, validation checks, a Power BI report and an interactive web dashboard.

**Live web dashboard:** https://soaer01.github.io/airline-flight-analytics-warehouse/ · **Power BI:** [`powerbi/Airline_Performance_Dashboard.pbix`](powerbi/Airline_Performance_Dashboard.pbix) ([PDF](docs/Airline_Performance_PowerBI.pdf))

![Power BI report, overview page](screenshots/powerbi/powerbi_overview.png)

## What it does

1. **Sample.** A Python script draws a 300,000-row stratified sample (by airline, year and month) from the 3-million-row Kaggle extract of the U.S. DOT on-time data, and checks the sample against the original on airline mix, cancellation and diversion rates, and date range.
2. **Stage and model.** Raw rows land in `staging.raw_flights`. SQL builds the dimensions (`dim_date`, `dim_airline`, `dim_airport`, `dim_cancellation_reason`; the DuckDB build also adds `dim_route`) and the `fact_flights` table, removing duplicate flights with `DISTINCT ON` and rejecting rows with unresolved keys.
3. **Validate.** Seven checks run on every build: row counts from staging to fact, no orphan keys, a unique fact grain, a reason for every cancellation, delays present where needed, no negative delay minutes, and dates in range. Results are written to `docs/data/quality.json` and shown on the dashboard.
4. **Tune.** Seven analytical queries were benchmarked with `EXPLAIN ANALYZE` before and after B-tree, boolean-column and composite indexes and a materialized view. The monthly airline aggregate fell from 108.2 ms to 0.19 ms with the materialized view; the smallest gain was 18%, on a date-range query.
5. **Report.** The build exports the star schema to Parquet for a five-page Power BI report with an airport drill-through page (`powerbi/`), and pre-aggregated marts to JSON for a static web dashboard (`docs/index.html`, GitHub Pages). The web dashboard uses the same Airline Ops theme as the Power BI report (dark sidebar, slate KPI tiles with gold values, 80% A15 status pills) and has six pages: Overview, Punctuality, Airlines, Airports, Disruptions, and Data & checks, with year and airline filters, prior-year deltas and click-to-filter. Screenshots are in `screenshots/web/`.

```
Kaggle DOT extract (3M rows)
   └─ data/reducing_flights_dataset_modified.py   stratified 300K sample
        └─ staging.raw_flights
             └─ dw.dim_date · dw.dim_airline · dw.dim_airport · dw.dim_route · dw.dim_cancellation_reason
                  └─ dw.fact_flights  ──  7 validation checks
                       ├─ Parquet (powerbi/data)  ──  Power BI report (powerbi/AirlinePerformance.pbip)
                       └─ marts (docs/data/dashboard.json)  ──  docs/index.html
```

## Star schema

![Star schema](screenshots/Airline_Star_Schema.PNG)

| Table | Grain / content |
|---|---|
| `fact_flights` | One row per flight (date, airline, flight number, origin, destination): delays, cancellation and diversion flags, distance, delay minutes by cause, scheduled and actual block time |
| `dim_date` | Calendar day, month, quarter, year, weekday |
| `dim_airline` | Airline code and name (18 airlines) |
| `dim_airport` | Airport code and city (379 airports); the DuckDB build adds name, state, latitude, longitude and elevation from [OurAirports](https://ourairports.com/data/) (`data/reference/`) |
| `dim_route` | Origin-destination pair, distance and stage-length band (DuckDB build; 7,091 routes) |
| `dim_cancellation_reason` | A carrier, B weather, C national air system, D security |

## Run it

**Option 1: DuckDB (one command, no database server).** `pipeline/build_warehouse.py` runs the same staging, dimension and fact logic as the PostgreSQL scripts, runs the checks, exports the web dashboard data and writes the Parquet files the Power BI report reads.

```bash
pip install -r requirements.txt
python pipeline/build_warehouse.py data/flights_sample_300k.parquet   # full 300K sample, about 3 s
python -m http.server 8000 --directory docs                           # open http://localhost:8000
```

Without an argument it uses the 15,000-row demo CSV, `data/reduced_flights_dataset_sample.csv`.

**Option 2: PostgreSQL.** Load the CSV into `staging.raw_flights` and run the scripts in `sql/` in order:

| Script | Purpose |
|---|---|
| `01_flight_schema.sql` | Schemas, dimensions, fact table, foreign keys, indexes |
| `02_ELT_ETL.sql` | Staging table, dimension loads (`ON CONFLICT DO NOTHING`), de-duplicated fact load, validation queries |
| `03_OLAP.sql` | Analytical queries: monthly volume, cancellation rate by airline, busiest routes, delay causes, airport delays, on-time rate |
| `04_MOLAP.sql` | Pre-aggregated summary tables with truncate-and-insert refresh |
| `05_Indexing_Partitioning.sql` | Before-and-after benchmarks for indexes and a materialized view |
| `06_Join_explain_examples.sql` | Hash, merge and nested-loop join plans |

## Metric definitions

- **On-time arrival rate:** flights that arrived within 15 minutes of schedule, divided by flights that operated (not cancelled, not diverted). This follows the U.S. DOT definition. The first version of the Power BI report used departure delay and replaced missing delays with 0, which counted cancelled flights as on time; the current Power BI report, the web dashboard and the DuckDB build use the corrected definition.
- **Cancellation and diversion rates:** cancelled or diverted flights divided by all scheduled flights.
- **Delay causes:** shares of the delay minutes that airlines attribute to each cause (carrier, late-arriving aircraft, national air system, weather, security).

## Findings from the sample

- The on-time arrival rate was 81.5% in 2019, rose to 90.7% in 2020 when schedules were cut, and fell to 79.7% in 2022 and 77.9% in January to August 2023.
- Endeavor Air (87.0%), Delta (86.3%) and Horizon Air (86.2%) had the highest on-time arrival rates across the period; Frontier (73.8%), JetBlue (73.9%) and Allegiant (75.2%) the lowest.
- Late-arriving aircraft (37.9%) and carrier causes (36.4%) account for about three quarters of attributed delay minutes; weather accounts for 5.9%.
- Cancellations peaked in March and April 2020. The source data records most of them under code D (security).
- Flights scheduled to leave between 6 and 9 a.m. arrived on time 88-90% of the time; those leaving between 5 and 9 p.m., 74-79%, on every day of the week (heatmap on the dashboard).

These come from a 10% stratified sample, so small airlines and airports carry wider uncertainty than the large ones.

## Power BI report

`powerbi/Airline_Performance_Dashboard.pbix` (also saved as the Power BI project `powerbi/AirlinePerformance.pbip`, and as a PDF in `docs/Airline_Performance_PowerBI.pdf`) imports the star schema from `powerbi/data/*.parquet`. It uses aviation measures and layouts rather than generic bar charts; the design notes and blueprints for other sectors are in [`docs/design/DASHBOARD_BLUEPRINTS.md`](docs/design/DASHBOARD_BLUEPRINTS.md).

- **Model:** `Flights` fact table with `Dates`, `Airline`, `Airport` (origin active, destination inactive), `Route` and `Cancellation Reason` dimensions, plus four small calculated tables (delay cause, delay band, punctuality stage, trend measure) that drive the waterfalls, delay-band chart, funnel and the measure picker. `Dates` is marked as the date table.
- **Aviation KPIs:** A15 (DOT on-time arrival), A0, D0, D15, completion factor, delay minutes per 100 flights by cause, minutes recovered en route, block-time variance, gap to the network in points, a rank among the selected airlines, and a status against an 80% A15 benchmark (ON TARGET / BELOW TARGET). Prior-year values use `SAMEPERIODLASTYEAR`, so 2023 (January to August) is compared with the same months of 2022.
- **Design:** a dark sidebar on every page with the logo and page navigation (the current page is highlighted), dark KPI tiles with gold values and prior-year change, white rounded cards for the charts, one gold accent for totals and the selected measure, and a Reset filters button next to the synced year and airline slicers. The theme is `AirlineOps.json` (written by the generator) and the logo is `powerbi/assets/airline_logo.png`.

| Page | Question | Main visuals |
|---|---|---|
| 1 · Overview | How did punctuality change from 2019 to 2023? | Five KPI tiles with prior-year change; a measure picker (A15, D15, D0, completion factor) that sets the gold line over monthly operated and cancelled flights; delay minutes per 100 flights built up by cause (waterfall) |
| 2 · Punctuality | How punctual is the operation, and where are minutes lost? | D0, D15, A0, A15, completion factor and minutes recovered en route; arrival delay by band; funnel from scheduled to A0; weekday-by-hour heatmap (cells under 50 operated flights left blank) |
| 3 · Airlines | Which airlines run the most reliable operation? | League table (rank, A15, status against 80%, gap to the network, completion factor, delay minutes per 100 flights) with in-cell colour and status pills; punctuality vs completion quadrant |
| 4 · Airports | Where does the network run well? | Airport map (latitude/longitude scatter coloured by A15), origin airports table, outcomes by stage length |
| 5 · Disruptions | What drives cancellations, and which days broke the schedule? | Cancellation KPI tiles, decomposition tree (reason, airline, airport, year, month), most-disrupted-days table |
| Airport detail | What does one airport's operation look like? | Hidden drill-through page: KPI tiles, departure banks by hour, on-time rate by hour, destinations, delay-cause waterfall, Back button |

**Workflows:** right-click an airport on the Airports page → Drill through → Airport detail (Back returns); click an airline on any visual to filter the page; the year and airline slicers are synced across pages, and Reset filters clears them.

| | |
|---|---|
| ![Punctuality](screenshots/powerbi/powerbi_punctuality.png) | ![Airlines](screenshots/powerbi/powerbi_airlines.png) |
| ![Airports](screenshots/powerbi/powerbi_airports.png) | ![Disruptions](screenshots/powerbi/powerbi_disruptions.png) |
| ![Airport detail (ATL)](screenshots/powerbi/powerbi_airport_detail.png) | |

The PDF in `docs/` has the five main pages; the drill-through page is hidden and appears only through Drill through (the screenshot above shows ATL).

To open it on another machine, open the `.pbix`, or open the `.pbip` and set the `DataFolder` parameter (Transform data → Manage parameters) to your `powerbi\data\` folder, then refresh. `powerbi/build_pbip.py` regenerates the project's model (TMDL), pages (PBIR), theme and logo resource from code; the decomposition tree's expanded levels were set in Power BI Desktop and are read back from `powerbi/tree_state.json`.

The first version of the report, `powerbi/Flights_Dashboard.pbix`, is kept for reference with its DAX in `powerbi/DAX_Measures.txt` and `powerbi/Advanced_DAX_Measure.txt`. Its on-time measure uses the older definition described above.

## Repository layout

```
data/        300K sample (Parquet), 15K demo CSV, sampling script, reference/ airport coordinates (OurAirports)
pipeline/    build_warehouse.py: DuckDB build, validation checks, mart export
sql/         PostgreSQL schema, ETL, OLAP, MOLAP, indexing and join scripts
docs/        index.html dashboard (GitHub Pages), data/ marts and quality results, PDF reports, design/ dashboard blueprints
powerbi/     Power BI report (.pbix and .pbip project), its generator, Parquet inputs, original report
screenshots/ Power BI, web dashboard, schema and query-plan screenshots
extras/      before-and-after query plans and index scripts
```

## Data source

U.S. Department of Transportation, Bureau of Transportation Statistics, on-time performance data, via the Kaggle dataset [Flight Delay and Cancellation Dataset (2019-2023)](https://www.kaggle.com/datasets/patrickzel/flight-delay-and-cancellation-dataset-2019-2023).

## License

MIT
