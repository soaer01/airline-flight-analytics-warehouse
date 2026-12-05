# Domain-specialized dashboard blueprints

A generic dashboard puts the same KPI cards and bar charts on any dataset. A domain dashboard uses the measures, layouts and workflows that people in that industry already work with. Section 1 is the blueprint behind this repository's Power BI report. Sections 2 to 5 apply the same method to other sectors.

## The method (any sector)

1. **Start from the decision, not the data.** Name the role (operations controller, network planner, ward manager) and the one question each page answers. Put the question in the page title.
2. **Use the sector's own KPIs, defined exactly as the industry defines them.** Write the definition next to the number: denominator, threshold and exclusions.
3. **Choose visuals that match how the domain already thinks.** Examples: a league table where the industry publishes rankings, a funnel for a process with drop-off, a waterfall for adding up causes, a map when location drives the answer, an hour-by-weekday grid for operations that run in shifts or banks.
4. **Build a workflow, not a single page.** Give a path from summary to cause to a single entity: overview → diagnostic page → decomposition tree → drill-through detail page.
5. **Colour carries meaning.** Use one hue for magnitude; diverging colours (two hues with a grey middle) only around a meaningful midpoint; status colours only for status. Every colour has a legend or a label.
6. **State uncertainty.** Hide or grey out cells with small samples, and say so in the subtitle.

---

## 1. Aviation: airline on-time performance (implemented)

**Readers:** airline operations control (daily), network planning (monthly), executives (quarterly).

**Data:** the U.S. DOT on-time sample in this repository (300,000 flights, January 2019 to August 2023): a star schema of flights with date, airline, airport (with coordinates), route and cancellation-reason dimensions.

### Domain KPIs

| KPI | Definition used here | Industry reference |
|---|---|---|
| A15 (on-time arrival) | Arrived within 15 minutes of schedule ÷ operated flights | U.S. DOT standard. Cirium uses 14:59; OAG counts cancellations as late |
| A0 | Arrived on or before schedule ÷ operated flights | Strict arrival punctuality |
| D0 | Departed on or before schedule ÷ operated flights | Strictest departure measure, used by operations control |
| D15 | Departed within 15 minutes ÷ operated flights | Departure counterpart of A15 |
| Completion factor | 1 − cancelled ÷ scheduled | Schedule reliability, paired with D0/A14 |
| Delay minutes per 100 flights | Attributed delay minutes ÷ operated flights × 100, split into late aircraft, carrier, NAS, weather and security | Normalized delay load. Causes are reported for arrivals 15+ minutes late |
| Minutes recovered en route | Average (departure delay − arrival delay) | Schedule buffer and catch-up in the air |
| Block-time variance | Average (actual − scheduled gate-to-gate minutes) | Schedule realism (in the model; not on a page) |

### Pages and signature visuals

| Page | Question | Visuals (why they fit aviation) |
|---|---|---|
| 1 · Overview | How did punctuality change from 2019 to 2023? | KPI tiles with change against the same months of the prior year; a **measure picker** (A15, D15, D0, completion factor) that sets the line over monthly operated and cancelled flights; **delay-minute waterfall by cause** |
| 2 · Punctuality | How punctual is the operation, and where are minutes lost? | D0/D15/A0/A15, completion factor and minutes recovered en route; **arrival-delay distribution** by band; **funnel** from scheduled to A0; **weekday × departure-hour heatmap**, the shape of hub banks |
| 3 · Airlines | Which airlines run the most reliable operation? | **Punctuality league table** (rank, A15, status against an 80% A15 benchmark chosen for this report, gap to the network in points, completion factor, delay minutes per 100 flights) with in-cell colour and status pills; **punctuality vs completion quadrant** |
| 4 · Airports | Where does the network run well? | **Airport map** drawn as a scatter of latitude and longitude, sized by departures and coloured by A15; airport table; outcome mix by stage length (short, medium, long haul) |
| 5 · Disruptions | What drives cancellations, and which days broke the schedule? | **Decomposition tree** (reason → airline → airport → year → month) for root cause; most-disrupted-days table with each day's main reason |
| Airport detail (drill-through) | What does one airport's operation look like? | Departure banks by hour, on-time rate by hour, destinations, delay-cause waterfall. Reached by right-clicking any airport → Drill through |

An earlier seven-page version also had separate Timing and Network pages and a routes table. They were merged into the pages above (the heatmap moved to Punctuality, the map and stage-length mix to Airports) so that each page answers one question.

### Visual design

The layout follows a common finance and HR report pattern: a dark sidebar with the logo and page navigation, a row of dark KPI tiles with one accent colour (gold) for the values, white rounded cards for the charts, a Reset filters button next to the slicers, and status pills (ON TARGET / BELOW TARGET) instead of red and green. Gold marks only totals and the selected measure, so it always points at the answer.

### Workflows

- **Root cause:** Overview (which cause) → Disruptions tree (which reason, airline, airport) → Airport detail.
- **Benchmarking:** Airlines league table → click an airline → every page filters to it (synced slicers) → Reset filters to clear.
- **Station review:** right-click an airport on the Airports page → Airport detail → Back button.

### Ideas not built (need more data)

- Turnaround time and minimum connection time compliance (needs tail numbers and gate times).
- Reactionary delay chains by aircraft rotation (needs tail numbers).
- Taxi-out and taxi-in against unimpeded times, as in FAA ASPM (needs wheels-off and wheels-on).
- Load factor, RASM and CASM (needs traffic and financial data).

---

## 2. Seismology: earthquake monitoring (fits the Quake Lakehouse project)

**Readers:** duty seismologist (minutes), network engineer (daily), public-information officer.

| KPI | Definition |
|---|---|
| Events in the last 24 h / 7 d at M ≥ 2.5, 4.5 and 6 | Counts by magnitude class against the same period last week |
| Largest event | Magnitude, place, depth and time (UTC) |
| Detection latency | Origin time to first catalogue publication, in minutes (median and P95) |
| Catalogue completeness magnitude (Mc) | Lowest magnitude reliably detected (from the Gutenberg-Richter fit) |
| Review status | Share of events reviewed vs automatic |
| Feed freshness | Minutes since the last successful ingest (green, amber or orange thresholds) |

**Signature visuals:** an epicentre map coloured by depth class and with fixed symbols per magnitude class (largest drawn last); a **Gutenberg-Richter plot** (log count vs magnitude) for completeness; a **depth cross-section** (distance along a fault vs depth); a cumulative-count curve to spot aftershock sequences; and a pipeline status strip (last run, checks passed).

**Workflow:** feed status → today's events → click an event → event detail (location, uncertainty, nearby historical events).

## 3. Healthcare: hospital patient flow (fits the MedGraph domain)

**Readers:** bed manager and nurse in charge (hourly), operations director (daily), clinical governance (monthly). Keep clinical, operational and financial measures on separate pages.

| KPI | Definition |
|---|---|
| Bed occupancy | Occupied ÷ staffed beds, by ward; threshold bands (for example ≥ 92% amber) |
| ED four-hour performance | Patients admitted, transferred or discharged within 4 hours of arrival ÷ attendances |
| Discharges before noon | Leading indicator of afternoon bed availability |
| Average length of stay | By specialty, against the expected stay for the case mix |
| 30-day readmission rate | Readmitted within 30 days ÷ discharges |
| Delayed transfers of care | Bed days occupied by medically fit patients |

**Signature visuals:** a **ward census board** (beds as a grid of cells coloured by status: occupied, cleaning, blocked, free); an **arrivals-by-hour vs discharges-by-hour** profile (the "flow gap"); a **patient-journey Sankey** (ED → assessment unit → ward → discharge destination); an **SPC run chart** with control limits instead of plain trend lines; and a length-of-stay distribution with the long-stay tail highlighted.

**Workflow:** hospital overview → ward with the most pressure → drill-through to ward census → patients past expected discharge date.

## 4. Logistics: last-mile delivery and supply chain

**Readers:** dispatch (hourly), depot manager (daily), customer-service lead.

| KPI | Definition |
|---|---|
| OTIF (on time, in full) | Orders delivered on the promised day with all lines ÷ orders |
| First-attempt delivery rate | Delivered on first attempt ÷ attempted |
| Dwell time | Minutes a vehicle spends at a stop or dock |
| Cost per drop | Route cost ÷ successful deliveries |
| Inventory days of supply | On-hand ÷ average daily demand |

**Signature visuals:** route maps with stop sequence; a **promise-vs-actual timeline** (Gantt-style) per vehicle; a **failure-reason Pareto**; a **dock-door schedule heatmap** (hour × door); and an OTIF decomposition (on-time failures vs in-full failures).

**Workflow:** network OTIF → worst depot → worst route → stop-level exceptions.

## 5. Energy: electricity grid operations

**Readers:** control-room operator (minutes), asset manager (monthly), regulator reporting.

| KPI | Definition |
|---|---|
| Load vs forecast | MW and percentage error (MAPE) by hour |
| Reserve margin | (Available capacity − peak load) ÷ peak load |
| SAIDI / SAIFI | Average outage minutes / outage count per customer |
| Renewable share | Share of generation from wind and solar, with curtailed MWh |
| Frequency deviation | Minutes outside the operating band |

**Signature visuals:** a **load curve with forecast band** (the "duck curve" in solar-heavy grids); a **generation stack** (stacked area by fuel, in merit order); a **single-line or substation map** with asset status; an **outage calendar heatmap**; and a **load-duration curve**.

**Workflow:** system status → region under stress → substation → feeder outage history.

---

## Sources

- OAG, [Punctuality League 2023](https://www.oag.com/hubfs/free-reports/2023/OAG-Punctuality-League-2023.pdf) and [on-time performance methodology](https://www.oag.com/on-time-performance-otp-star-ratings): 15-minute rule, cancellations counted as late, 80% status-coverage requirement.
- Cirium, on-time performance reviews (as reported by [CTV News](https://www.ctvnews.ca/world/article/the-worlds-most-punctual-airlines-and-airports-in-2025/)): arrival within 14:59 minutes; Platinum awards weigh schedule execution and recovery.
- AirlineGeeks, [Diving into airline operational KPIs](https://airlinegeeks.com/2023/11/23/diving-into-airline-operational-kpis/), and id1, [77 airline operations KPIs](https://www.id1.de/2020/10/02/77-airline-operations-kpis-to-track-for-improved-operations/): D0, A14, completion factor, delay minutes per flight.
- FAA, [ASPM Airport Efficiency Manual](https://aspmhelp.faa.gov/index/ASPM_Airport_Efficiency_Manual.html) and [Operational Performance Review dashboard](https://aspmhelp.faa.gov/index/ASPM_Operational_Performance_Review.html): hourly aggregation, taxi times against unimpeded times.
- Healthcare patient-flow measures: [FanRuan, dashboard examples by industry](https://fanruan.com/en/blog/big-data-dashboard-examples-by-industry) and [DEV Community, healthcare dashboard best practices](https://dev.to/singlaneetu9/healthcare-dashboard-design-best-practices-for-hospitals-3ehe).
- Aviation Power BI examples reviewed for contrast (mostly generic bar and donut layouts): [ZoomCharts flight delay analysis](https://www.zoomcharts.com/en/microsoft-power-bi-custom-visuals/dashboard-and-report-examples/view/flight-delay-analysis-power-bi), [Maven Analytics flight delays project](https://mavenanalytics.io/project/18179).

The seismology, logistics and energy blueprints are design proposals built on standard definitions in those fields (Gutenberg-Richter completeness, OTIF, SAIDI/SAIFI). They are not taken from a single source.
