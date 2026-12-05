"""Generate the Power BI project (PBIP) for the airline warehouse.

Writes the semantic model (TMDL) and the report pages (PBIR) into
powerbi/AirlinePerformance.SemanticModel and powerbi/AirlinePerformance.Report.
The model imports the star-schema Parquet files in powerbi/data, which
pipeline/build_warehouse.py exports.

Usage:  python powerbi/build_pbip.py
Then open powerbi/AirlinePerformance.pbip in Power BI Desktop and refresh.
"""
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "AirlinePerformance.SemanticModel" / "definition"
REPORT = ROOT / "AirlinePerformance.Report"
DATA_FOLDER = str(ROOT / "data") + "\\"

T = "\t"


def gid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "airline-pbip/" + name))


def q(name):
    """Quote a TMDL object name when it has spaces or symbols."""
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


# --------------------------------------------------------------------------- model

def parquet_source(file, steps=()):
    lines = ["let",
             f'    Source = Parquet.Document(File.Contents(DataFolder & "{file}"))']
    prev = "Source"
    for i, (name, expr) in enumerate(steps):
        lines[-1] += ","
        lines.append(f"    {name} = {expr.replace('PREV', prev)}")
        prev = name
    lines += ["in", f"    {prev}"]
    return lines


def table(name, columns, source, measures=(), extra=()):
    out = [f"table {q(name)}", f"{T}lineageTag: {gid('t/' + name)}"]
    out += [f"{T}{e}" for e in extra]
    out.append("")
    for m in measures:
        out.append(f"{T}measure {q(m['name'])} = ```")
        for ln in m["dax"].strip("\n").split("\n"):
            out.append(f"{T*3}{ln}")
        out.append(f"{T*3}```")
        out.append(f"{T*2}formatString: {m.get('fmt', '0')}")
        if m.get("folder"):
            out.append(f"{T*2}displayFolder: {m['folder']}")
        out.append(f"{T*2}lineageTag: {gid('m/' + m['name'])}")
        out.append("")
    for c in columns:
        cname, dtype, src = c[0], c[1], c[2]
        opts = c[3] if len(c) > 3 else {}
        out.append(f"{T}column {q(cname)}")
        out.append(f"{T*2}dataType: {dtype}")
        if opts.get("hidden"):
            out.append(f"{T*2}isHidden")
        if opts.get("key"):
            out.append(f"{T*2}isKey")
        if opts.get("fmt"):
            out.append(f"{T*2}formatString: {opts['fmt']}")
        if opts.get("cat"):
            out.append(f"{T*2}dataCategory: {opts['cat']}")
        out.append(f"{T*2}lineageTag: {gid('c/' + name + '/' + cname)}")
        out.append(f"{T*2}summarizeBy: {opts.get('sum', 'none')}")
        out.append(f"{T*2}sourceColumn: {src}")
        if opts.get("sortBy"):
            out.append(f"{T*2}sortByColumn: {q(opts['sortBy'])}")
        out.append("")
        out.append(f"{T*2}annotation SummarizationSetBy = User")
        out.append("")
    if isinstance(source, str):  # calculated table (DAX)
        out.append(f"{T}partition {q(name)} = calculated")
        out.append(f"{T*2}mode: import")
        out.append(f"{T*2}source = {source}")
    else:
        out.append(f"{T}partition {q(name)} = m")
        out.append(f"{T*2}mode: import")
        out.append(f"{T*2}source =")
        out += [f"{T*4}{ln}" for ln in source]
    out.append("")
    return "\n".join(out) + "\n"


OPERATED = "Flights[Cancelled] = FALSE(), Flights[Diverted] = FALSE()"

MEASURES = [
    # volume and rates
    dict(name="Total Flights", dax="COUNTROWS(Flights)", fmt="#,0", folder="Volume"),
    dict(name="Cancelled Flights", dax="CALCULATE(COUNTROWS(Flights), Flights[Cancelled] = TRUE())", fmt="#,0", folder="Volume"),
    dict(name="Diverted Flights", dax="CALCULATE(COUNTROWS(Flights), Flights[Diverted] = TRUE())", fmt="#,0", folder="Volume"),
    dict(name="Operated Flights", dax=f"CALCULATE(COUNTROWS(Flights), {OPERATED})", fmt="#,0", folder="Volume"),
    dict(name="On-Time Flights", dax="CALCULATE([Operated Flights], Flights[Arrival Delay] <= 15)", fmt="#,0", folder="Volume"),
    dict(name="On-Time Arrival %", dax="-- U.S. DOT definition: arrived within 15 minutes of schedule, among flights that operated\nDIVIDE([On-Time Flights], [Operated Flights])", fmt="0.0%", folder="Rates"),
    dict(name="On-Time % (min 50 flights)", dax="-- blank where fewer than 50 flights operated, so tiny samples do not stretch the heatmap scale\nIF([Operated Flights] >= 50, [On-Time Arrival %])", fmt="0.0%", folder="Rates"),
    dict(name="Avg Arrival Delay", dax=f"CALCULATE(AVERAGE(Flights[Arrival Delay]), {OPERATED})", fmt="0.0", folder="Rates"),
    dict(name="Avg Departure Delay", dax=f"CALCULATE(AVERAGE(Flights[Departure Delay]), {OPERATED})", fmt="0.0", folder="Rates"),
    dict(name="Cancellation %", dax="DIVIDE([Cancelled Flights], [Total Flights])", fmt="0.00%", folder="Rates"),
    dict(name="Diversion %", dax="DIVIDE([Diverted Flights], [Total Flights])", fmt="0.00%", folder="Rates"),
    # delay causes (minutes)
    dict(name="Late aircraft", dax="SUM(Flights[Late Aircraft Delay Min])", fmt="#,0", folder="Delay causes"),
    dict(name="Carrier", dax="SUM(Flights[Carrier Delay Min])", fmt="#,0", folder="Delay causes"),
    dict(name="National Air System", dax="SUM(Flights[NAS Delay Min])", fmt="#,0", folder="Delay causes"),
    dict(name="Weather", dax="SUM(Flights[Weather Delay Min])", fmt="#,0", folder="Delay causes"),
    dict(name="Security", dax="SUM(Flights[Security Delay Min])", fmt="#,0", folder="Delay causes"),
    # airline-operations KPIs (D0/D15/A0/A15, completion factor; see docs/design/DASHBOARD_BLUEPRINTS.md)
    dict(name="Late Flights", dax="[Operated Flights] - [On-Time Flights]", fmt="#,0", folder="Punctuality"),
    dict(name="D0 %", dax=f"-- departed on or before schedule, among operated flights\nDIVIDE(CALCULATE([Operated Flights], Flights[Departure Delay] <= 0), [Operated Flights])", fmt="0.0%", folder="Punctuality"),
    dict(name="D15 %", dax="-- departed within 15 minutes of schedule\nDIVIDE(CALCULATE([Operated Flights], Flights[Departure Delay] <= 15), [Operated Flights])", fmt="0.0%", folder="Punctuality"),
    dict(name="A0 %", dax="-- arrived on or before schedule\nDIVIDE(CALCULATE([Operated Flights], Flights[Arrival Delay] <= 0), [Operated Flights])", fmt="0.0%", folder="Punctuality"),
    dict(name="Completion Factor", dax="-- share of scheduled flights not cancelled\n1 - [Cancellation %]", fmt="0.00%", folder="Punctuality"),
    dict(name="Minutes Recovered En Route", dax=f"-- average departure delay minus arrival delay: schedule buffer and en-route catch-up\nCALCULATE(AVERAGEX(Flights, Flights[Departure Delay] - Flights[Arrival Delay]), {OPERATED})", fmt="0.0", folder="Punctuality"),
    dict(name="Block Time Variance", dax=f"-- actual minus scheduled gate-to-gate time, minutes\nCALCULATE(AVERAGEX(Flights, Flights[Actual Block Min] - Flights[Sched Block Min]), {OPERATED})", fmt="+0.0;-0.0;0.0", folder="Punctuality"),
    dict(name="Attributed Delay Minutes", dax="[Late aircraft] + [Carrier] + [National Air System] + [Weather] + [Security]", fmt="#,0", folder="Delay causes"),
    dict(name="Delay Min per 100 Flights", dax="-- attributed delay minutes (reported for flights 15+ minutes late) per 100 operated flights\nDIVIDE([Attributed Delay Minutes], [Operated Flights]) * 100", fmt="#,0", folder="Delay causes"),
    dict(name="Carrier-Caused Share", dax="DIVIDE([Carrier], [Attributed Delay Minutes])", fmt="0.0%", folder="Delay causes"),
    dict(name="Delay Min per 100 Flights by Cause", dax="""VAR c = SELECTEDVALUE('Delay Cause'[Cause])
VAR m = SWITCH(c, "Late aircraft", [Late aircraft], "Carrier", [Carrier], "National Air System", [National Air System],
               "Weather", [Weather], "Security", [Security])
RETURN DIVIDE(m, [Operated Flights]) * 100""", fmt="#,0", folder="Delay causes"),
    dict(name="Network On-Time %", dax="CALCULATE([On-Time Arrival %], REMOVEFILTERS(Airline))", fmt="0.0%", folder="Scorecard"),
    dict(name="On-Time vs Network", dax="([On-Time Arrival %] - [Network On-Time %]) * 100", fmt="+0.0;-0.0;0.0", folder="Scorecard"),
    dict(name="On-Time Rank", dax="IF(HASONEVALUE(Airline[Airline]), RANKX(ALLSELECTED(Airline[Airline]), [On-Time Arrival %], , DESC, Dense))", fmt="0", folder="Scorecard"),
    dict(name="Share of Flights", dax="DIVIDE([Total Flights], CALCULATE([Total Flights], REMOVEFILTERS(Airline)))", fmt="0.0%", folder="Scorecard"),
    dict(name="Band Share Within 15", dax="""-- share of operated flights whose arrival delay falls in the selected band (on-time bands)
VAR lo = SELECTEDVALUE('Delay Band'[Lower]) VAR hi = SELECTEDVALUE('Delay Band'[Upper])
RETURN IF(SELECTEDVALUE('Delay Band'[Status]) = "On time",
    DIVIDE(CALCULATE([Operated Flights], Flights[Arrival Delay] >= lo, Flights[Arrival Delay] < hi), [Operated Flights]))""", fmt="0.0%", folder="Punctuality"),
    dict(name="Band Share Late", dax="""VAR lo = SELECTEDVALUE('Delay Band'[Lower]) VAR hi = SELECTEDVALUE('Delay Band'[Upper])
RETURN IF(SELECTEDVALUE('Delay Band'[Status]) = "Late",
    DIVIDE(CALCULATE([Operated Flights], Flights[Arrival Delay] >= lo, Flights[Arrival Delay] < hi), [Operated Flights]))""", fmt="0.0%", folder="Punctuality"),
    dict(name="Stage Flights", dax="""VAR s = SELECTEDVALUE('Punctuality Stage'[Sort])
RETURN SWITCH(s,
    1, [Total Flights],
    2, [Operated Flights],
    3, CALCULATE([Operated Flights], Flights[Departure Delay] <= 15),
    4, [On-Time Flights],
    5, CALCULATE([Operated Flights], Flights[Arrival Delay] <= 0))""", fmt="#,0", folder="Punctuality"),
    dict(name="D15 % (busy hours)", dax="-- hours with at least 1% of the operated flights in the current filter\nIF([Operated Flights] >= 0.01 * CALCULATE([Operated Flights], REMOVEFILTERS(Flights[Sched Dep Hour])), [D15 %])", fmt="0.0%", folder="Punctuality"),
    dict(name="A15 % (busy hours)", dax="IF([Operated Flights] >= 0.01 * CALCULATE([Operated Flights], REMOVEFILTERS(Flights[Sched Dep Hour])), [On-Time Arrival %])", fmt="0.0%", folder="Punctuality"),
    # network and airports
    dict(name="Arrivals", dax="CALCULATE([Total Flights], USERELATIONSHIP(Flights[Dest Airport Key], Airport[Airport Key]))", fmt="#,0", folder="Network"),
    dict(name="Map Latitude", dax="-- contiguous U.S. only, so the scatter-chart map keeps its shape\nVAR lat = AVERAGE(Airport[Latitude]) VAR lon = AVERAGE(Airport[Longitude])\nRETURN IF(lat >= 24 && lat <= 50 && lon >= -125 && lon <= -66, lat)", fmt="0.00", folder="Network"),
    dict(name="Map Longitude", dax="VAR lat = AVERAGE(Airport[Latitude]) VAR lon = AVERAGE(Airport[Longitude])\nRETURN IF(lat >= 24 && lat <= 50 && lon >= -125 && lon <= -66, lon)", fmt="0.00", folder="Network"),
    dict(name="Airport Title", dax="""IF(HASONEVALUE(Airport[Airport Code]),
    SELECTEDVALUE(Airport[Airport Code]) & "  " & SELECTEDVALUE(Airport[Airport Name]) & ", " & SELECTEDVALUE(Airport[City]),
    "Right-click an airport on another page and choose Drill through > Airport detail")""", fmt="General", folder="Network"),
    # disruption
    dict(name="Weather Share of Cancellations", dax="DIVIDE(CALCULATE([Cancelled Flights], 'Cancellation Reason'[Code] = \"B\"), [Cancelled Flights])", fmt="0.0%", folder="Disruption"),
    dict(name="Worst Day Cancellations", dax="MAXX(VALUES(Dates[Date]), [Cancelled Flights])", fmt="#,0", folder="Disruption"),
    dict(name="Main Cancellation Reason", dax="""IF([Cancelled Flights] > 0,
    VAR t = ADDCOLUMNS(VALUES('Cancellation Reason'[Reason]), "@n", [Cancelled Flights])
    RETURN MAXX(TOPN(1, t, [@n], DESC), 'Cancellation Reason'[Reason]))""", fmt="General", folder="Disruption"),
    # prior year (same months: Dates holds Jan 2019 to Aug 2023)
    dict(name="Total Flights PY", dax="CALCULATE([Total Flights], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="#,0", folder="Prior year"),
    dict(name="On-Time Arrival % PY", dax="CALCULATE([On-Time Arrival %], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="0.0%", folder="Prior year"),
    dict(name="Avg Arrival Delay PY", dax="CALCULATE([Avg Arrival Delay], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="0.0", folder="Prior year"),
    dict(name="Cancellation % PY", dax="CALCULATE([Cancellation %], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="0.00%", folder="Prior year"),
    dict(name="Diversion % PY", dax="CALCULATE([Diversion %], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="0.00%", folder="Prior year"),
]


def compare(name, cur, py, expr):
    return dict(name=name, fmt="General", folder="Prior year", dax=f"""
VAR yr = SELECTEDVALUE(Dates[Year])
VAR cur = [{cur}]
VAR py = [{py}]
RETURN
    IF(
        ISBLANK(yr), "Jan 2019 to Aug 2023",
        IF(
            ISBLANK(py), "No prior year in the data",
            {expr} & " vs " & (yr - 1) & IF(yr = 2023, " (Jan-Aug)", "")
        )
    )""")


MEASURES += [
    compare("Flights vs PY", "Total Flights", "Total Flights PY", 'FORMAT(DIVIDE(cur - py, py), "+0.0%;-0.0%;0.0%")'),
    compare("On-Time vs PY", "On-Time Arrival %", "On-Time Arrival % PY", 'FORMAT((cur - py) * 100, "+0.0;-0.0;0.0") & " pts"'),
    compare("Arrival Delay vs PY", "Avg Arrival Delay", "Avg Arrival Delay PY", 'FORMAT(cur - py, "+0.0;-0.0;0.0") & " min"'),
    compare("Cancellation vs PY", "Cancellation %", "Cancellation % PY", 'FORMAT((cur - py) * 100, "+0.00;-0.00;0.00") & " pts"'),
    compare("Diversion vs PY", "Diversion %", "Diversion % PY", 'FORMAT((cur - py) * 100, "+0.00;-0.00;0.00") & " pts"'),
]

MEASURES += [
    dict(name="Selected Punctuality", fmt="0.0%", folder="Overview", dax="""-- the measure picked in the Overview selector (A15 when nothing is picked)
VAR m = SELECTEDVALUE('Trend Measure'[Measure], "A15 on-time")
RETURN SWITCH(m,
    "A15 on-time", [On-Time Arrival %],
    "A0 on-time", [A0 %],
    "D15 on-time", [D15 %],
    "D0 on-time", [D0 %],
    "Completion factor", [Completion Factor],
    "Cancellation rate", [Cancellation %])"""),
    dict(name="Delay Min per 100 Flights PY", dax="CALCULATE([Delay Min per 100 Flights], SAMEPERIODLASTYEAR(Dates[Date]))", fmt="#,0", folder="Prior year"),
    compare("Delay Min per 100 vs PY", "Delay Min per 100 Flights", "Delay Min per 100 Flights PY", 'FORMAT(DIVIDE(cur - py, py), "+0.0%;-0.0%;0.0%")'),
    # scorecard status against the report's 80% A15 benchmark
    dict(name="A15 Benchmark", dax="0.80", fmt="0%", folder="Scorecard"),
    dict(name="A15 Status", fmt="General", folder="Scorecard",
         dax='IF(NOT ISBLANK([On-Time Arrival %]), IF([On-Time Arrival %] >= [A15 Benchmark], "ON TARGET", "BELOW TARGET"))'),
    dict(name="A15 Status Fill", fmt="General", folder="Scorecard",
         dax='IF(NOT ISBLANK([On-Time Arrival %]), IF([On-Time Arrival %] >= [A15 Benchmark], "#E3E7F4", "#FCEBC7"))'),
    dict(name="A15 Status Font", fmt="General", folder="Scorecard",
         dax='IF(NOT ISBLANK([On-Time Arrival %]), IF([On-Time Arrival %] >= [A15 Benchmark], "#2E3650", "#8A5A00"))'),
]

HIDDEN_KEY = {"hidden": True, "fmt": "0"}

TABLES = {
    "Dates": table(
        "Dates",
        [("Date Key", "int64", "date_key", HIDDEN_KEY),
         ("Date", "dateTime", "full_date", {"key": True, "fmt": "yyyy-mm-dd"}),
         ("Day", "int64", "day", {"fmt": "0"}),
         ("Month Number", "int64", "month", {"hidden": True, "fmt": "0"}),
         ("Month", "string", "month_name", {"sortBy": "Month Number"}),
         ("Month Start", "dateTime", "month_start", {"fmt": "mmm yyyy"}),
         ("Quarter", "int64", "quarter", {"fmt": "0"}),
         ("Year", "int64", "year", {"fmt": "0"}),
         ("Weekday", "string", "day_of_week", {"sortBy": "Weekday Number"}),
         ("Weekday Number", "int64", "iso_dow", {"hidden": True, "fmt": "0"})],
        parquet_source("dim_date.parquet", [
            ("Typed", 'Table.TransformColumnTypes(PREV, {{"full_date", type date}})'),
            ("MonthStart", 'Table.AddColumn(PREV, "month_start", each Date.StartOfMonth([full_date]), type date)'),
            ("MonthName", 'Table.AddColumn(PREV, "month_name", each Date.ToText([full_date], [Format = "MMM", Culture = "en-US"]), type text)'),
        ]),
        extra=["dataCategory: Time"],
    ),
    "Airline": table(
        "Airline",
        [("Airline Key", "int64", "airline_key", HIDDEN_KEY),
         ("Airline Code", "string", "airline_code"),
         ("Airline", "string", "airline_short"),
         ("Airline Name", "string", "airline_name")],
        parquet_source("dim_airline.parquet", [
            # "Delta Air Lines Inc." -> "Delta", "ExpressJet Airlines LLC d/b/a aha!" -> "ExpressJet"
            ("Short", 'Table.AddColumn(PREV, "airline_short", each '
                      'let n0 = if Text.Contains([airline_name], " d/b/a") then Text.BeforeDelimiter([airline_name], " d/b/a") else [airline_name], '
                      'cut = (s as text, xs as list) => List.Accumulate(xs, s, (a, x) => if Text.EndsWith(a, x) then Text.Start(a, Text.Length(a) - Text.Length(x)) else a), '
                      'n1 = cut(n0, {" Inc.", " Co.", " LLC"}), '
                      'n2 = cut(n1, {" Airlines", " Air Lines", " Airways", " Airline"}) '
                      'in Text.Trim(n2), type text)'),
        ]),
    ),
    "Airport": table(
        "Airport",
        [("Airport Key", "int64", "airport_key", HIDDEN_KEY),
         ("Airport Code", "string", "airport_code"),
         ("City", "string", "city"),
         ("Airport Name", "string", "airport_name"),
         ("State", "string", "state", {"cat": "StateOrProvince"}),
         ("Latitude", "double", "latitude", {"cat": "Latitude", "fmt": "0.0000"}),
         ("Longitude", "double", "longitude", {"cat": "Longitude", "fmt": "0.0000"}),
         ("Elevation (ft)", "int64", "elevation_ft", {"fmt": "#,0"})],
        parquet_source("dim_airport.parquet"),
    ),
    "Route": table(
        "Route",
        [("Route Key", "int64", "route_key", HIDDEN_KEY),
         ("Origin Code", "string", "origin_code"),
         ("Dest Code", "string", "dest_code"),
         ("Route", "string", "route"),
         ("Distance (mi)", "double", "distance_miles", {"fmt": "#,0"}),
         ("Distance Band", "string", "distance_band")],
        parquet_source("dim_route.parquet"),
    ),
    "Delay Cause": table(
        "Delay Cause",
        [("Cause", "string", "[Cause]", {"sortBy": "Cause Sort"}),
         ("Cause Sort", "int64", "[Cause Sort]", {"hidden": True, "fmt": "0"})],
        'DATATABLE("Cause", STRING, "Cause Sort", INTEGER, {{"Late aircraft", 1}, {"Carrier", 2}, {"National Air System", 3}, {"Weather", 4}, {"Security", 5}})',
    ),
    "Delay Band": table(
        "Delay Band",
        [("Band", "string", "[Band]", {"sortBy": "Band Sort"}),
         ("Band Sort", "int64", "[Band Sort]", {"hidden": True, "fmt": "0"}),
         ("Lower", "int64", "[Lower]", {"hidden": True, "fmt": "0"}),
         ("Upper", "int64", "[Upper]", {"hidden": True, "fmt": "0"}),
         ("Status", "string", "[Status]")],
        'DATATABLE("Band", STRING, "Band Sort", INTEGER, "Lower", INTEGER, "Upper", INTEGER, "Status", STRING, '
        '{{"15+ early", 1, -100000, -15, "On time"}, {"1-15 early", 2, -15, 0, "On time"}, {"0-15 late", 3, 0, 16, "On time"}, '
        '{"16-30 late", 4, 16, 31, "Late"}, {"31-60 late", 5, 31, 61, "Late"}, {"61-120 late", 6, 61, 121, "Late"}, '
        '{"121-180 late", 7, 121, 181, "Late"}, {"180+ late", 8, 181, 100000, "Late"}})',
    ),
    "Punctuality Stage": table(
        "Punctuality Stage",
        [("Stage", "string", "[Stage]", {"sortBy": "Sort"}),
         ("Sort", "int64", "[Sort]", {"hidden": True, "fmt": "0"})],
        'DATATABLE("Stage", STRING, "Sort", INTEGER, {{"Scheduled", 1}, {"Operated", 2}, '
        '{"D15 departed", 3}, {"A15 arrived", 4}, {"A0 arrived", 5}})',
    ),
    "Trend Measure": table(
        "Trend Measure",
        [("Measure", "string", "[Measure]", {"sortBy": "Order"}),
         ("Order", "int64", "[Order]", {"hidden": True, "fmt": "0"})],
        'DATATABLE("Measure", STRING, "Order", INTEGER, {{"A15 on-time", 1}, {"D15 on-time", 2}, '
        '{"D0 on-time", 3}, {"Completion factor", 4}})',
    ),
    "Cancellation Reason": table(
        "Cancellation Reason",
        [("Cancellation Reason Key", "int64", "cancellation_reason_key", HIDDEN_KEY),
         ("Code", "string", "code"),
         ("Reason", "string", "description")],
        parquet_source("dim_cancellation_reason.parquet"),
    ),
    "Flights": table(
        "Flights",
        [("Flight Key", "int64", "fact_flight_key", HIDDEN_KEY),
         ("Date Key", "int64", "date_key", HIDDEN_KEY),
         ("Airline Key", "int64", "airline_key", HIDDEN_KEY),
         ("Origin Airport Key", "int64", "origin_airport_key", HIDDEN_KEY),
         ("Dest Airport Key", "int64", "dest_airport_key", HIDDEN_KEY),
         ("Cancellation Reason Key", "int64", "cancellation_reason_key", HIDDEN_KEY),
         ("Flight Number", "int64", "flight_number", {"fmt": "0"}),
         ("Sched Dep Hour", "int64", "sched_dep_hour", {"fmt": "0"}),
         ("Departure Delay", "double", "dep_delay_minutes", {"fmt": "0", "sum": "sum"}),
         ("Arrival Delay", "double", "arr_delay_minutes", {"fmt": "0", "sum": "sum"}),
         ("Cancelled", "boolean", "cancelled_flag"),
         ("Diverted", "boolean", "diverted_flag"),
         ("Distance", "double", "distance_miles", {"fmt": "#,0", "sum": "sum"}),
         ("Route Key", "int64", "route_key", HIDDEN_KEY),
         ("Sched Block Min", "double", "sched_block_min", {"fmt": "0", "sum": "sum", "hidden": True}),
         ("Actual Block Min", "double", "actual_block_min", {"fmt": "0", "sum": "sum", "hidden": True}),
         ("Air Time Min", "double", "air_time_min", {"fmt": "0", "sum": "sum", "hidden": True}),
         ("Carrier Delay Min", "double", "delay_carrier_min", {"hidden": True, "fmt": "0", "sum": "sum"}),
         ("Weather Delay Min", "double", "delay_weather_min", {"hidden": True, "fmt": "0", "sum": "sum"}),
         ("NAS Delay Min", "double", "delay_nas_min", {"hidden": True, "fmt": "0", "sum": "sum"}),
         ("Security Delay Min", "double", "delay_security_min", {"hidden": True, "fmt": "0", "sum": "sum"}),
         ("Late Aircraft Delay Min", "double", "delay_late_ac_min", {"hidden": True, "fmt": "0", "sum": "sum"})],
        parquet_source("fact_flights.parquet"),
        measures=MEASURES,
    ),
}

RELATIONSHIPS = [
    ("Flights", "Date Key", "Dates", "Date Key", True),
    ("Flights", "Airline Key", "Airline", "Airline Key", True),
    ("Flights", "Origin Airport Key", "Airport", "Airport Key", True),
    ("Flights", "Dest Airport Key", "Airport", "Airport Key", False),
    ("Flights", "Cancellation Reason Key", "Cancellation Reason", "Cancellation Reason Key", True),
    ("Flights", "Route Key", "Route", "Route Key", True),
]


def write_model():
    tables_dir = MODEL / "tables"
    if tables_dir.exists():
        shutil.rmtree(tables_dir)
    tables_dir.mkdir(parents=True)
    for name, text in TABLES.items():
        (tables_dir / f"{name}.tmdl").write_text(text, encoding="utf-8")

    rel = []
    for ft, fc, tt, tc, active in RELATIONSHIPS:
        rel.append(f"relationship {gid('r/' + ft + fc + tt)}")
        if not active:
            rel.append(f"{T}isActive: false")
        rel.append(f"{T}fromColumn: {q(ft)}.{q(fc)}")
        rel.append(f"{T}toColumn: {q(tt)}.{q(tc)}")
        rel.append("")
    (MODEL / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")

    (MODEL / "expressions.tmdl").write_text(
        f'expression DataFolder = "{DATA_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"{T}lineageTag: {gid('e/DataFolder')}\n\n"
        f"{T}annotation PBI_ResultType = Text\n\n", encoding="utf-8")

    order = ["DataFolder"] + list(TABLES)
    model = [
        "model Model",
        f"{T}culture: en-US",
        f"{T}defaultPowerBIDataSourceVersion: powerBI_V3",
        f"{T}sourceQueryCulture: en-US",
        f"{T}dataAccessOptions",
        f"{T*2}legacyRedirects",
        f"{T*2}returnErrorValuesAsNull",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        f"annotation PBI_QueryOrder = {json.dumps(order)}",
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
    ]
    model += [f"ref table {q(n)}" for n in TABLES]
    model += ["", "ref cultureInfo en-US", ""]
    (MODEL / "model.tmdl").write_text("\n".join(model), encoding="utf-8")


# --------------------------------------------------------------------------- report
# Look: dark sidebar with logo and page navigator, dark KPI tiles with gold values, rounded
# white cards on a light canvas, one gold accent (as in common Power BI "sidebar" report designs).

VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.2.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json"

INK, MUTED = "#1b1f2a", "#5f6677"
SIDEBAR, SLATE, SLATE_MID, LIGHT = "#22283a", "#2e3650", "#5b6585", "#c9ccd8"
GOLD, CANVAS = "#f2b233", "#eceef3"
TILE_TEXT, TILE_SUB = "#e6e8f0", "#aab0c4"
X0, XW = 226, 1044          # content area: x from 226 to 1270
LOGO = "airline_logo.png"


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s(text):
    return lit("'" + text.replace("'", "''") + "'")


def color(hex_):
    return {"solid": {"color": s(hex_)}}


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(prop, entity="Flights"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(field, display=None):
    inner = field.get("Column") or field.get("Measure")
    entity = inner["Expression"]["SourceRef"]["Entity"]
    p = {"field": field, "queryRef": f"{entity}.{inner['Property']}", "nativeQueryRef": inner["Property"]}
    if display:
        p["displayName"] = display
    return p


def query(roles, sort=None, direction="Descending"):
    qs = {role: {"projections": [proj(*f) if isinstance(f, tuple) else proj(f) for f in fields]}
          for role, fields in roles.items()}
    out = {"queryState": qs}
    if sort is not None:
        out["sortDefinition"] = {"sort": [{"field": sort, "direction": direction}], "isDefaultSort": True}
    return out


def container(title=None, subtitle=None, bg=True, border=True, padding=None, fill="#ffffff", radius=12):
    vco = {}
    if title:
        vco["title"] = [{"properties": {"show": lit("true"), "text": s(title), "fontSize": lit("12D"),
                                        "fontColor": color(INK), "bold": lit("true"),
                                        "fontFamily": s("Segoe UI Semibold")}}]
    else:
        vco["title"] = [{"properties": {"show": lit("false")}}]
    if subtitle:
        vco["subTitle"] = [{"properties": {"show": lit("true"), "text": s(subtitle), "fontSize": lit("9D"),
                                           "fontColor": color(MUTED)}}]
    vco["background"] = [{"properties": {"show": lit("true" if bg else "false"), "color": color(fill),
                                         "transparency": lit("0D")}}]
    vco["border"] = [{"properties": {"show": lit("true" if border else "false"), "color": color("#e1e4ec"),
                                     "radius": lit(f"{radius}D")}}]
    vco["dropShadow"] = [{"properties": {"show": lit("false")}}]
    vco["visualHeader"] = [{"properties": {"show": lit("true" if title else "false")}}]
    if padding is not None:
        # padding: one number for all sides, or a dict such as {"top": 4, "bottom": 10, ...}
        sides = padding if isinstance(padding, dict) else dict.fromkeys(("top", "bottom", "left", "right"), padding)
        vco["padding"] = [{"properties": {k: lit(f"{v}D") for k, v in sides.items()}}]
    return vco


class Page:
    def __init__(self, name, display, hidden=False):
        self.name, self.display, self.hidden, self.visuals, self.z = name, display, hidden, [], 0

    def add(self, name, x, y, w, h, vtype, q=None, objects=None, vco=None, extra=None):
        self.z += 1000
        v = {"$schema": VC_SCHEMA, "name": name,
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
             "visual": {"visualType": vtype}}
        if q:
            v["visual"]["query"] = q
        if objects:
            v["visual"]["objects"] = objects
        if vco:
            v["visual"]["visualContainerObjects"] = vco
        v["visual"]["drillFilterOtherVisuals"] = True
        if extra:
            v["visual"].update(extra)
        self.visuals.append(v)
        return v


def textbox(page, name, x, y, w, h, paragraphs, bg=False, border=False, fill="#ffffff", radius=12,
            padding=None, align=None):
    paras = []
    for runs in paragraphs:
        para = {"textRuns": [{"value": t, "textStyle": st} for t, st in runs]}
        if align:
            para["horizontalTextAlignment"] = align
        paras.append(para)
    page.add(name, x, y, w, h, "textbox",
             objects={"general": [{"properties": {"paragraphs": paras}}]},
             vco=container(bg=bg, border=border, padding=(8 if bg else 0) if padding is None else padding,
                           fill=fill, radius=radius))


def panel(page, name, x, y, w, h, fill, radius=12):
    """Empty rounded rectangle used as a backdrop (sidebar, KPI tiles)."""
    textbox(page, name, x, y, w, h, [[(" ", {"fontSize": "6pt"})]], bg=True, border=False, fill=fill,
            radius=radius, padding=0)


# ---- shared page furniture

def sidebar(p):
    panel(p, "sideBg", 10, 10, 200, 700, SIDEBAR, radius=16)
    p.add("logo", 45, 24, 130, 98, "image",
          objects={"general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
              "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": LOGO}}}}}],
                   "imageScaling": [{"properties": {"imageScalingType": s("Fit")}}]},
          vco=container(bg=False, border=False, padding=0))
    textbox(p, "brand", 20, 126, 180, 56, [
        [("AIRLINE OPS", {"fontWeight": "bold", "fontSize": "15pt", "color": "#ffffff", "fontFamily": "Segoe UI Bold"})],
        [("U.S. flight performance 2019-2023", {"fontSize": "8pt", "color": TILE_SUB})],
    ], align="center")
    p.add("nav", 22, 206, 176, 270, "pageNavigator",
          objects={"layout": [{"properties": {"orientation": lit("1D")}}],
                   "pages": [{"properties": {"showHiddenPages": lit("false"), "showTooltipPages": lit("false")}}]},
          vco=container(bg=False, border=False, padding=0))
    textbox(p, "sideNote", 22, 626, 176, 76, [
        [("Data", {"fontWeight": "bold", "fontSize": "8pt", "color": TILE_TEXT})],
        [("U.S. DOT sample, 300K flights, 2019 to Aug 2023", {"fontSize": "8pt", "color": TILE_SUB})],
        [("Right-click an airport for detail", {"fontSize": "8pt", "color": TILE_SUB})],
    ])


def button(p, name, x, y, w, h, text, icon, link):
    p.add(name, x, y, w, h, "actionButton",
          objects={"icon": [{"properties": {"show": lit("true")}},
                            {"properties": {"shapeType": s(icon), "lineColor": color("#ffffff"),
                                            "padding": lit("6D")}, "selector": {"id": "default"}}],
                   "text": [{"properties": {"show": lit("true")}},
                            {"properties": {"text": s(text), "fontSize": lit("9D"), "fontColor": color("#ffffff"),
                                            "fontFamily": s("Segoe UI Semibold")}, "selector": {"id": "default"}}],
                   "fill": [{"properties": {"show": lit("true")}},
                            {"properties": {"fillColor": color(SLATE), "transparency": lit("0D")},
                             "selector": {"id": "default"}}],
                   "outline": [{"properties": {"show": lit("false")}}]},
          vco={"visualLink": [{"properties": {"show": lit("true"), "type": s(link)}}],
               "title": [{"properties": {"show": lit("false")}}],
               "border": [{"properties": {"show": lit("false"), "radius": lit("10D")}}]})


def header(p, title, subtitle, slicers=True):
    textbox(p, "header", X0, 8, 600, 58, [
        [(title, {"fontWeight": "bold", "fontSize": "18pt", "color": INK, "fontFamily": "Segoe UI Semibold"})],
        [(subtitle, {"fontSize": "9pt", "color": MUTED})],
    ])
    if not slicers:
        return
    for nm, field, label, x, w in [("slicerYear", col("Dates", "Year"), "Year", 836, 126),
                                   ("slicerAirline", col("Airline", "Airline"), "Airline", 970, 186)]:
        # Card is 66 px tall: about 20 px header + 30 px dropdown box + padding, with 10 px clear at
        # the bottom so the dropdown's underline never touches the card's rounded edge.
        v = p.add(nm, x, 4, w, 66, "slicer",
                  q=query({"Values": [field]}),
                  objects={"data": [{"properties": {"mode": s("Dropdown")}}],
                           "header": [{"properties": {"show": lit("true"), "text": s(label), "fontSize": lit("9D"),
                                                      "fontColor": color(MUTED)}}],
                           "items": [{"properties": {"fontSize": lit("10D")}}]},
                  vco=container(padding={"top": 4, "bottom": 10, "left": 10, "right": 10}, radius=10))
        v["visual"]["syncGroup"] = {"groupName": label, "fieldChanges": True, "filterChanges": True}
    button(p, "reset", 1164, 17, 106, 40, "Reset filters", "reset", "ClearAllSlicers")


def kpi_tiles(p, items, y=74, h=96):
    """Dark tiles with gold values. items: (measure, label, delta measure or None)."""
    n, gap = len(items), 12
    w = (XW - gap * (n - 1)) // n
    for i, (m, label, delta) in enumerate(items):
        x = X0 + i * (w + gap)
        panel(p, f"kpiBg{i}", x, y, w, h, SLATE)
        p.add(f"kpi{i}", x, y + 4, w, (h - 28) if delta else (h - 8), "card",
              q=query({"Values": [(meas(m), label)]}),
              objects={"labels": [{"properties": {"fontSize": lit("24D"), "color": color(GOLD), "fontFamily": s("Segoe UI Semibold"),
                                                  "labelDisplayUnits": lit("1D")}}],
                       "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("10D"),
                                                          "color": color(TILE_TEXT)}}]},
              vco=container(bg=False, border=False, padding=0))
        if delta:
            p.add(f"kpi{i}delta", x, y + h - 28, w, 24, "card",
                  q=query({"Values": [(meas(delta), "vs prior year")]}),
                  objects={"labels": [{"properties": {"fontSize": lit("9D"), "color": color(TILE_SUB)}}],
                           "categoryLabels": [{"properties": {"show": lit("false")}}]},
                  vco=container(bg=False, border=False, padding=0))


def gradient(measure_name, lo="#f3f4f8", hi="#8089b4", entity="Flights"):
    """Sequential background colour rule (one hue, light to dark) bound to a measure."""
    return {"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
        "Input": meas(measure_name, entity),
        "FillRule": {"linearGradient2": {
            "min": {"color": {"Literal": {"Value": f"'{lo}'"}}},
            "max": {"color": {"Literal": {"Value": f"'{hi}'"}}},
            "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{entity}.{measure_name}"}}


def gold_gradient(measure_name):
    return gradient(measure_name, lo="#fffaf0", hi=GOLD)


def field_colour(target_measure, prop, colour_measure):
    """Colour a column's cells from a measure that returns a hex code (status labels)."""
    return {"properties": {prop: {"solid": {"color": {"expr": meas(colour_measure)}}}},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"Flights.{target_measure}"}}


def series_colour(measure_name, hex_, entity="Flights"):
    return {"properties": {"fill": color(hex_)}, "selector": {"metadata": f"{entity}.{measure_name}"}}


def axes_clean(val_show=True, categorical=False):
    o = {"categoryAxis": [{"properties": {"showAxisTitle": lit("false"), "gridlineShow": lit("false")}}],
         "valueAxis": [{"properties": {"show": lit("true" if val_show else "false"), "showAxisTitle": lit("false")}}]}
    if categorical:
        o["categoryAxis"][0]["properties"]["axisType"] = s("Categorical")
    return o


def legend_top():
    return [{"properties": {"show": lit("true"), "position": s("Top"), "fontSize": lit("9D"), "showTitle": lit("false")}}]


def table_style(size=10):
    return {"columnHeaders": [{"properties": {"fontSize": lit(f"{size}D"), "bold": lit("true"), "fontColor": color(INK),
                                              "wordWrap": lit("true")}}],
            "grid": [{"properties": {"gridVertical": lit("false"), "gridHorizontal": lit("true"),
                                     "gridHorizontalColor": color("#eceef3"), "rowPadding": lit("4D")}}],
            "total": [{"properties": {"totals": lit("false")}}]}


def waterfall(p, name, x, y, w, h, title, subtitle):
    cause = col("Delay Cause", "Cause")
    p.add(name, x, y, w, h, "waterfallChart",
          q=query({"Category": [cause], "Y": [(meas("Delay Min per 100 Flights by Cause"), "Delay minutes per 100 flights")]},
                  sort=cause, direction="Ascending"),
          objects={**axes_clean(),
                   "sentimentColors": [{"properties": {"increaseFill": color(SLATE), "decreaseFill": color(LIGHT),
                                                       "totalFill": color(GOLD)}}],
                   "labels": [{"properties": {"show": lit("true"), "fontSize": lit("10D"), "color": color(INK),
                                              "bold": lit("true"), "labelDisplayUnits": lit("1D")}}],
                   "legend": [{"properties": {"show": lit("false")}}]},
          vco=container(title, subtitle))


# ---- pages

def overview():
    p = Page("overview", "Overview")
    sidebar(p)
    header(p, "Airline Performance Overview",
           "A15 = arrived within 15 min of schedule, among operated flights. Pick a year to compare with the prior year.")
    kpi_tiles(p, [("Total Flights", "Flights (sample)", "Flights vs PY"),
                  ("On-Time Arrival %", "A15 on-time arrival", "On-Time vs PY"),
                  ("Avg Arrival Delay", "Avg arrival delay (min)", "Arrival Delay vs PY"),
                  ("Cancellation %", "Cancellation rate", "Cancellation vs PY"),
                  ("Delay Min per 100 Flights", "Delay minutes per 100 flights", "Delay Min per 100 vs PY")])

    p.add("measurePicker", X0, 182, 214, 300, "slicer",
          q=query({"Values": [col("Trend Measure", "Measure")]}),
          objects={"data": [{"properties": {"mode": s("Basic")}}],
                   "general": [{"properties": {"orientation": lit("1D")}}],
                   "selection": [{"properties": {"singleSelect": lit("true"), "strictSingleSelect": lit("true")}}],
                   "header": [{"properties": {"show": lit("false")}}],
                   "items": [{"properties": {"fontSize": lit("11D")}}]},
          vco=container("Punctuality measure", "Choose the gold line", padding=10))

    month = col("Dates", "Month Start")
    p.add("trend", X0 + 226, 182, XW - 226, 300, "lineStackedColumnComboChart",
          q=query({"Category": [month],
                   "Y": [(meas("Operated Flights"), "Operated flights"), (meas("Cancelled Flights"), "Cancelled flights")],
                   "Y2": [(meas("Selected Punctuality"), "Selected measure")]},
                  sort=month, direction="Ascending"),
          objects={"categoryAxis": [{"properties": {"showAxisTitle": lit("false"), "gridlineShow": lit("false")}}],
                   "valueAxis": [{"properties": {"showAxisTitle": lit("false"), "secShowAxisTitle": lit("false")}}],
                   "dataPoint": [series_colour("Operated Flights", SLATE), series_colour("Cancelled Flights", LIGHT),
                                 series_colour("Selected Punctuality", GOLD)],
                   "lineStyles": [{"properties": {"strokeWidth": lit("3D"), "showMarker": lit("false")}}],
                   "legend": legend_top()},
          vco=container("Flights per month and the selected punctuality measure",
                        "Bars: operated and cancelled flights. Gold line: the measure chosen on the left. April 2020 is the COVID-19 schedule cut."))

    waterfall(p, "causeWaterfall", X0, 494, XW, 214,
              "Where delay comes from: delay minutes per 100 flights, built up by cause",
              "Delay causes are reported for arrivals 15+ minutes late. The gold bar is the total.")
    return p


def punctuality():
    p = Page("punctuality", "Punctuality")
    sidebar(p)
    header(p, "Punctuality and Timing",
           "Airline-operations measures for operated flights, and how punctuality changes through the day and week.")
    kpi_tiles(p, [("D0 %", "D0 departures", None),
                  ("D15 %", "D15 departures", None),
                  ("A0 %", "A0 arrivals", None),
                  ("On-Time Arrival %", "A15 arrivals (DOT)", None),
                  ("Completion Factor", "Completion factor", None),
                  ("Minutes Recovered En Route", "Min recovered en route", None)])
    band = col("Delay Band", "Band")
    p.add("delayBands", X0, 182, 620, 250, "columnChart",
          q=query({"Category": [band], "Y": [(meas("Band Share Within 15"), "Within 15 minutes"),
                                              (meas("Band Share Late"), "More than 15 minutes late")]},
                  sort=band, direction="Ascending"),
          objects={**axes_clean(val_show=False),
                   "dataPoint": [series_colour("Band Share Within 15", SLATE), series_colour("Band Share Late", GOLD)],
                   "labels": [{"properties": {"show": lit("true"), "fontSize": lit("9D"), "color": color(INK)}},
                              {"properties": {"color": color("#ffffff")},
                               "selector": {"metadata": "Flights.Band Share Within 15"}}],
                   "legend": legend_top()},
          vco=container("Arrival delay distribution (share of operated flights)",
                        "The DOT on-time line sits between '0-15 late' and '16-30 late'"))
    stage = col("Punctuality Stage", "Stage")
    p.add("funnel", X0 + 632, 182, XW - 632, 250, "funnel",
          q=query({"Category": [stage], "Y": [(meas("Stage Flights"), "Flights")]},
                  sort=stage, direction="Ascending"),
          objects={"dataPoint": [{"properties": {"fill": color(SLATE)}}],
                   "labels": [{"properties": {"show": lit("true"), "fontSize": lit("9D"), "labelDisplayUnits": lit("1D"),
                                              "color": color("#ffffff")}}],
                   "percentBarLabel": [{"properties": {"show": lit("true")}}],
                   "categoryAxis": [{"properties": {"fontSize": lit("9D")}}]},
          vco=container("From schedule to on-time arrival", "Each step keeps the flights that met the standard"))
    ontime = meas("On-Time % (min 50 flights)")
    p.add("heatmap", X0, 444, XW, 264, "pivotTable",
          q=query({"Rows": [col("Dates", "Weekday")], "Columns": [col("Flights", "Sched Dep Hour")],
                   "Values": [(ontime, "On-time %")]}),
          objects={"values": [{"properties": {"fontSize": lit("10D")}},
                              gradient("On-Time % (min 50 flights)", lo="#fbf3df", hi="#7d86b0")],
                   "columnHeaders": [{"properties": {"fontSize": lit("10D"), "alignment": s("Center")}}],
                   "rowHeaders": [{"properties": {"fontSize": lit("10D")}}],
                   "subTotals": [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}],
                   "grid": [{"properties": {"gridVertical": lit("false"), "gridHorizontal": lit("false")}}]},
          vco=container("A15 on-time rate by weekday and scheduled departure hour (0-23)",
                        "Darker = more punctual. Delay builds through the day as late aircraft stay late. Blank cells had fewer than 50 operated flights."))
    return p


def airlines():
    p = Page("airlines", "Airlines")
    sidebar(p)
    header(p, "Airline Scorecard",
           "Punctuality league table in the style of industry on-time rankings, ranked by A15 among the airlines selected.")
    airline = col("Airline", "Airline")
    p.add("league", X0, 74, 730, 634, "tableEx",
          q=query({"Values": [(meas("On-Time Rank"), "Rank"), airline,
                              (meas("Total Flights"), "Flights"),
                              (meas("On-Time Arrival %"), "A15 on-time"),
                              (meas("A15 Status"), "Status (80%)"),
                              (meas("On-Time vs Network"), "vs network"),
                              (meas("Completion Factor"), "Completion"),
                              (meas("Delay Min per 100 Flights"), "Delay min/100")]},
                  sort=meas("On-Time Rank"), direction="Ascending"),
          objects={**table_style(10),
                   "values": [{"properties": {"fontSize": lit("10D")}},
                              gradient("On-Time Arrival %"), gradient("Completion Factor"),
                              gold_gradient("Delay Min per 100 Flights"),
                              field_colour("A15 Status", "backColor", "A15 Status Fill"),
                              field_colour("A15 Status", "fontColor", "A15 Status Font")]},
          vco=container("Punctuality league table",
                        "Slate: higher is better (on-time, completion). Gold: more delay minutes. Status uses an 80% A15 benchmark."))
    p.add("quadrant", X0 + 742, 74, XW - 742, 300, "scatterChart",
          q=query({"Category": [airline],
                   "X": [(meas("Completion Factor"), "Completion factor")],
                   "Y": [(meas("On-Time Arrival %"), "A15 on-time")],
                   "Size": [(meas("Total Flights"), "Flights")]}),
          objects={"categoryAxis": [{"properties": {"showAxisTitle": lit("true"), "fontSize": lit("8D"), "gridlineShow": lit("false")}}],
                   "valueAxis": [{"properties": {"showAxisTitle": lit("true"), "fontSize": lit("8D")}}],
                   "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("8D"), "color": color(MUTED)}}],
                   "dataPoint": [{"properties": {"fill": color(SLATE)}}],
                   "bubbles": [{"properties": {"bubbleSize": lit("-30L")}}]},
          vco=container("Punctuality vs schedule completion", "Top right: flies the schedule and arrives on time"))
    B = {"fontWeight": "bold", "fontSize": "9pt", "color": INK}
    N = {"fontSize": "9pt", "color": MUTED}
    gap = [(" ", {"fontSize": "4pt"})]
    textbox(p, "readme", X0 + 742, 386, XW - 742, 322, [
        [("Reading the scorecard", {"fontWeight": "bold", "fontSize": "11pt", "color": INK})], gap,
        [("A15 ", B), ("is the U.S. DOT on-time standard (Cirium uses arrival within 14:59). Cancellations are shown separately as the completion factor; OAG's league counts them as late.", N)], gap,
        [("80% benchmark ", B), ("is a reference line chosen for this report, not a regulation. The network average for 2019-2023 is about 82%.", N)], gap,
        [("vs network ", B), ("is the gap to all selected airlines in percentage points.", N)], gap,
        [("Delay min/100 ", B), ("is delay minutes per 100 operated flights, from the causes airlines report for arrivals 15+ minutes late.", N)],
    ], bg=True, border=True)
    return p


def airports():
    p = Page("airports", "Airports")
    sidebar(p)
    header(p, "Airports and Network",
           "Where the network runs well. Right-click an airport on the map or in the table for its detail page.")
    code = col("Airport", "Airport Code")
    p.add("airportMap", X0, 74, 600, 410, "scatterChart",
          q=query({"Category": [code],
                   "X": [(meas("Map Longitude"), "Longitude")],
                   "Y": [(meas("Map Latitude"), "Latitude")],
                   "Size": [(meas("Total Flights"), "Departures")],
                   "Tooltips": [(meas("On-Time Arrival %"), "On-time arrival"), (meas("Avg Departure Delay"), "Avg dep. delay (min)")]}),
          objects={"categoryAxis": [{"properties": {"show": lit("false"), "showAxisTitle": lit("false"), "gridlineShow": lit("false")}}],
                   "valueAxis": [{"properties": {"show": lit("false"), "showAxisTitle": lit("false"), "gridlineShow": lit("false")}}],
                   "legend": [{"properties": {"show": lit("false")}}],
                   "bubbles": [{"properties": {"bubbleSize": lit("-20L")}}],
                   "categoryLabels": [{"properties": {"show": lit("false")}}],
                   "dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": {"FillRule": {
                       "Input": meas("On-Time % (min 50 flights)"),
                       "FillRule": {"linearGradient3": {
                           "min": {"color": {"Literal": {"Value": f"'{GOLD}'"}}},
                           "mid": {"color": {"Literal": {"Value": "'#d5d7e0'"}}},
                           "max": {"color": {"Literal": {"Value": f"'{SLATE}'"}}},
                           "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'specificColor'"}},
                                                    "color": {"Literal": {"Value": "'#d5d7e0'"}}}}}}}}}}},
                                  "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]},
          vco=container("Airport network map",
                        "Size = departures. Colour = A15: gold lower, grey middle, slate higher. Contiguous U.S."))
    p.add("airportTable", X0 + 612, 74, XW - 612, 634, "tableEx",
          q=query({"Values": [(code, "Airport"), col("Airport", "City"),
                              (meas("Total Flights"), "Departures"),
                              (meas("On-Time Arrival %"), "A15"),
                              (meas("Cancellation %"), "Cancelled")]},
                  sort=meas("Total Flights")),
          objects={**table_style(10),
                   "values": [{"properties": {"fontSize": lit("10D")}}, gradient("On-Time Arrival %")]},
          vco=container("Origin airports by departures", "Small airports have few sampled flights"))
    outcomes = [("On-Time Flights", "On time (A15)", SLATE), ("Late Flights", "Late (>15 min)", GOLD),
                ("Cancelled Flights", "Cancelled", "#8e94a8"), ("Diverted Flights", "Diverted", "#e7d9b0")]
    band = col("Route", "Distance Band")
    p.add("haulMix", X0, 496, 600, 212, "hundredPercentStackedBarChart",
          q=query({"Category": [band], "Y": [(meas(m), lab) for m, lab, _ in outcomes]},
                  sort=band, direction="Ascending"),
          objects={**axes_clean(val_show=False),
                   "dataPoint": [series_colour(m, c) for m, _, c in outcomes],
                   "labels": [{"properties": {"show": lit("true"), "fontSize": lit("8D"), "color": color("#ffffff")}}],
                   "legend": legend_top()},
          vco=container("Flight outcomes by stage length", "Short, medium and long haul by route distance"))
    return p


def disruptions():
    p = Page("disruptions", "Disruptions")
    sidebar(p)
    header(p, "Cancellations and Disruptions",
           "What drives cancellations, and which days broke the schedule. Click + in the tree to split further.")
    kpi_tiles(p, [("Cancelled Flights", "Cancelled flights", None),
                  ("Completion Factor", "Completion factor", None),
                  ("Diverted Flights", "Diverted flights", None),
                  ("Weather Share of Cancellations", "Weather share of cancellations", None),
                  ("Worst Day Cancellations", "Most cancellations on one day", None)])
    # query, sort and expanded levels (Reason > Weather > Airline) as saved by Power BI Desktop
    state = json.loads((ROOT / "tree_state.json").read_text(encoding="utf-8"))
    p.add("rootCause", X0, 182, 640, 526, "decompositionTreeVisual",
          q=state["query"], objects=state["objects"],
          vco=container("Cancellation root-cause tree", "Reason, then airline. Click + to add origin airport, year or month."),
          extra={"expansionStates": state["expansionStates"]})
    p.add("worstDays", X0 + 652, 182, XW - 652, 526, "tableEx",
          q=query({"Values": [(col("Dates", "Date"), "Date"),
                              (meas("Cancelled Flights"), "Cancelled"),
                              (meas("Cancellation %"), "Cancel rate"),
                              (meas("Main Cancellation Reason"), "Main reason")]},
                  sort=meas("Cancelled Flights")),
          objects={**table_style(10),
                   "values": [{"properties": {"fontSize": lit("10D")}}, gold_gradient("Cancelled Flights")]},
          vco=container("Most disrupted days", "Ranked by cancelled flights in the sample"))
    return p


def airport_detail():
    p = Page("airportDetail", "Airport detail", hidden=True)
    p.drillthrough = col("Airport", "Airport Code")
    sidebar(p)
    p.add("title", X0, 12, 900, 50, "card",
          q=query({"Values": [(meas("Airport Title"), "Airport")]}),
          objects={"labels": [{"properties": {"fontSize": lit("17D"), "color": color(INK), "bold": lit("true"),
                                              "fontFamily": s("Segoe UI Semibold")}}],
                   "categoryLabels": [{"properties": {"show": lit("false")}}]},
          vco=container(bg=False, border=False, padding=0))
    button(p, "back", 1164, 18, 106, 38, "Back", "back", "Back")
    kpi_tiles(p, [("Total Flights", "Departures (sample)", None), ("Arrivals", "Arrivals (sample)", None),
                  ("D15 %", "D15 departures", None), ("On-Time Arrival %", "A15 of departing flights", None),
                  ("Avg Departure Delay", "Avg departure delay (min)", None), ("Cancellation %", "Cancellation rate", None)])
    hour = col("Flights", "Sched Dep Hour")
    p.add("banks", X0, 182, 520, 250, "columnChart",
          q=query({"Category": [hour], "Y": [(meas("Total Flights"), "Departures")]}, sort=hour, direction="Ascending"),
          objects={**axes_clean(categorical=True), "dataPoint": [{"properties": {"fill": color(SLATE)}}],
                   "legend": [{"properties": {"show": lit("false")}}]},
          vco=container("Departure banks: departures by scheduled hour", "Peaks show the airport's busiest waves"))
    p.add("hourOtp", X0 + 532, 182, XW - 532, 250, "lineChart",
          q=query({"Category": [hour], "Y": [(meas("On-Time % (min 50 flights)"), "A15 on-time")]}, sort=hour, direction="Ascending"),
          objects={**axes_clean(categorical=True), "dataPoint": [{"properties": {"fill": color(GOLD)}}],
                   "lineStyles": [{"properties": {"strokeWidth": lit("3D"), "showMarker": lit("true")}}],
                   "legend": [{"properties": {"show": lit("false")}}]},
          vco=container("A15 on-time arrival by departure hour", "Hours with fewer than 50 operated flights are left out"))
    p.add("destinations", X0, 444, 520, 264, "tableEx",
          q=query({"Values": [(col("Route", "Dest Code"), "To"), (col("Route", "Distance (mi)"), "Miles"),
                              (meas("Total Flights"), "Flights"), (meas("On-Time Arrival %"), "A15"),
                              (meas("Avg Arrival Delay"), "Avg arr. delay")]},
                  sort=meas("Total Flights")),
          objects={**table_style(10), "values": [{"properties": {"fontSize": lit("10D")}}, gradient("On-Time Arrival %")]},
          vco=container("Destinations served", "Sorted by flights in the sample"))
    waterfall(p, "causes", X0 + 532, 444, XW - 532, 264,
              "Delay minutes per 100 departures, by cause", "Flights departing this airport. Gold = total.")
    return p


NAV_STATES = {
    "fill": [{"$id": "default", "show": True, "fillColor": {"solid": {"color": SIDEBAR}}, "transparency": 0},
             {"$id": "hover", "show": True, "fillColor": {"solid": {"color": "#343c55"}}, "transparency": 0},
             {"$id": "selected", "show": True, "fillColor": {"solid": {"color": "#ffffff"}}, "transparency": 0}],
    "text": [{"$id": "default", "show": True, "fontColor": {"solid": {"color": TILE_TEXT}}, "fontSize": 12,
              "fontFamily": "Segoe UI Semibold", "horizontalAlignment": "left", "leftMargin": 18},
             {"$id": "hover", "fontColor": {"solid": {"color": "#ffffff"}}, "fontSize": 12,
              "fontFamily": "Segoe UI Semibold", "horizontalAlignment": "left", "leftMargin": 18},
             {"$id": "selected", "fontColor": {"solid": {"color": INK}}, "fontSize": 12,
              "fontFamily": "Segoe UI Semibold", "horizontalAlignment": "left", "leftMargin": 18}],
    "outline": [{"$id": "default", "show": False}],
    "shape": [{"$id": "default", "tileShape": "rectangleRounded", "roundEdge": 10}],
    "glow": [{"$id": "default", "show": False}],
    "shadow": [{"$id": "default", "show": False}],
}

THEME = {
    "name": "Airline Ops",
    "dataColors": [SLATE, GOLD, "#8e94a8", SLATE_MID, "#e7d9b0", "#a9772a", "#3f6e9e", "#c9ccd8"],
    "foreground": INK, "foregroundNeutralSecondary": MUTED, "foregroundNeutralTertiary": "#8a90a0",
    "background": "#ffffff", "backgroundLight": "#f5f6f9", "backgroundNeutral": "#e1e4ec",
    "tableAccent": SLATE, "good": SLATE, "neutral": "#8e94a8", "bad": GOLD,
    "textClasses": {
        "callout": {"fontSize": 24, "fontFace": "Segoe UI Semibold", "color": INK},
        "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
        "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": INK},
        "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": MUTED},
    },
    "visualStyles": {
        "page": {"*": {"background": [{"color": {"solid": {"color": CANVAS}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": CANVAS}}, "transparency": 0}]}},
        "*": {"*": {"valueAxis": [{"gridlineColor": {"solid": {"color": "#eceef3"}}, "gridlineThickness": 1}]}},
        "pageNavigator": {"*": NAV_STATES},
    },
}


def write_report():
    defn = REPORT / "definition"
    pages_dir = defn / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages = [overview(), punctuality(), airlines(), airports(), disruptions(), airport_detail()]
    for pg in pages:
        d = pages_dir / pg.name
        (d / "visuals").mkdir(parents=True)
        page = {"$schema": PAGE_SCHEMA, "name": pg.name, "displayName": pg.display,
                "displayOption": "FitToPage", "height": 720, "width": 1280}
        if pg.hidden:
            page["visibility"] = "HiddenInViewMode"
        dt = getattr(pg, "drillthrough", None)
        if dt:
            page["filterConfig"] = {"filters": [{"name": "drillAirport", "field": dt, "type": "Categorical",
                                                 "howCreated": "Drillthrough"}]}
            page["pageBinding"] = {"name": gid("pb/" + pg.name), "type": "Drillthrough", "parameters": [
                {"name": "drillAirportParam", "boundFilter": "drillAirport", "asAggregation": False,
                 "qnaSingleSelectRequired": False, "fieldExpr": dt}]}
        (d / "page.json").write_text(json.dumps(page, indent=2), encoding="utf-8")
        for v in pg.visuals:
            vd = d / "visuals" / v["name"]
            vd.mkdir()
            (vd / "visual.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.name for p in pages], "activePageName": pages[0].name}, indent=2), encoding="utf-8")

    res_dir = REPORT / "StaticResources" / "RegisteredResources"
    res_dir.mkdir(parents=True, exist_ok=True)
    for old in res_dir.glob("*"):
        old.unlink()
    (res_dir / "AirlineOps.json").write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    shutil.copy(ROOT / "assets" / LOGO, res_dir / LOGO)

    rpt_path = defn / "report.json"
    rpt = json.loads(rpt_path.read_text(encoding="utf-8"))
    base = rpt["themeCollection"]["baseTheme"]
    rpt["themeCollection"]["customTheme"] = {"name": "AirlineOps.json",
                                             "reportVersionAtImport": base["reportVersionAtImport"],
                                             "type": "RegisteredResources"}
    rpt["resourcePackages"] = [r for r in rpt["resourcePackages"] if r["type"] != "RegisteredResources"]
    rpt["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources", "items": [
        {"name": "AirlineOps.json", "path": "AirlineOps.json", "type": "CustomTheme"},
        {"name": LOGO, "path": LOGO, "type": "Image"}]})
    rpt_path.write_text(json.dumps(rpt, indent=2), encoding="utf-8")


if __name__ == "__main__":
    write_model()
    write_report()
    print("Wrote", MODEL.parent.name, "and", REPORT.name)
