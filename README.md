# ✈️ U.S. Airline Flight Performance Analytics Data Warehouse

**End-to-End Data Warehouse | PostgreSQL | Star Schema | ETL/ELT | Performance Optimization | Power BI Dashboard**

A production-grade analytics solution built on **U.S. domestic flight data (2019–2023)** to enable deep insights into on-time performance, delays, cancellations, and operational efficiency.

---

### 🏆 Key Achievements & Business Impact
- Designed and implemented a **Kimball-style star schema** data warehouse supporting OLAP analytics
- Built **robust ETL pipeline** in PostgreSQL handling data cleansing, deduplication, and enrichment
- Achieved **up to 99.8% query performance improvement** through indexing, materialized views, and query tuning
- Delivered an **executive Power BI dashboard** (one-page cockpit) as the single source of truth for flight reliability KPIs
- Uncovered actionable insights: **58% of delays are carrier-controllable**, leading to targeted operational recommendations

---

### 🛠 Tech Stack
- **Database**: PostgreSQL
- **Modeling**: Star Schema (Fact + Dimension tables)
- **ETL/ELT**: Pure SQL
- **Data Preparation**: Python (pandas) – stratified sampling and dataset reduction
- **Analytics**: OLAP queries, MOLAP pre-aggregations
- **Visualization**: Power BI (DAX measures, slicers, conditional formatting)
- **Optimization**: B-tree, bitmap, composite indexes; materialized views

---

### 📊 Data Model (Star Schema)
**Fact Table**: `fact_flights`  
**Dimensions**: `dim_date`, `dim_airline`, `dim_airport`, `dim_cancellation_reason`

Schema: [`sql/01_flight_schema.sql`](./sql/01_flight_schema.sql)  
Data Model View: ![Power BI Data Model](screenshots/Power_BI%20Data_Model_View.PNG)

---

### ⚡ Performance Optimization
- B-tree, bitmap, and composite indexes
- Materialized views for heavy aggregations
- Join strategy analysis (Hash, Merge, Nested Loop)

**Before vs After** screenshots in [`extras/After Optimization/`](./extras/After%20Optimization/) and [`extras/Before Optimization/`](./extras/Before%20Optimization/)  
**Improvement Summary**: ![Performance Optimization](extras/Performance_Optimization_Improvement.PNG)  
**Full Reports**:  
- [Optimization Report.pdf](./docs/Optimization%20Report.pdf)  
- [Insight Report.pdf](./docs/Insight%20Report.pdf)  
- [Airline Performance Analytics Overview.pdf](./docs/Airline%20Performance%20Analytics%20Overview.pdf)

---

### 📈 Power BI Executive Dashboard

One-page cockpit with slicers for Year, Airline, and Airport.

**Key Visuals:**

![Business KPIs](screenshots/Page%20Form/Business_KPIs.PNG)  
![Total Flights by Airline](screenshots/Total_Flights.PNG)  
![On-Time % by Airline](screenshots/Airline_On_Time_%.PNG)  
![Delay Causes Breakdown](screenshots/Delay_Causes.PNG)  
![Cancellations & Average Delays](screenshots/Cancellation&Delay.PNG)  
![Destination-wise Detailed Metrics](screenshots/Page%20Form/Detailed_Metrics_Destination-wise.PNG)

**DAX Measures**:  
- [`powerbi/DAX_Measures.txt`](./powerbi/DAX_Measures.txt)  
- [`powerbi/Advanced_DAX_Measure.txt`](./powerbi/Advanced_DAX_Measure.txt)

**Dashboard File**: [`powerbi/Flights_Dashboard.pbix`](./powerbi/Flights_Dashboard.pbix)

---

### 🔍 Key Business Insights (2019–2023)
- **Market Leaders**: Southwest, Delta, American (>65% share)
- **Reliability Leaders**: Endeavor, Horizon, Republic (~87–88% on-time)
- **Improvement Opportunities**: Allegiant, Frontier, JetBlue
- **Root Cause**: 58% of delay minutes are carrier-controllable (especially Late Aircraft)
- **Seasonality**: Highest cancellations in weather-heavy months; peak delays in summer

---

### 📁 Data Handling
- **Source**: [Kaggle - Flight Delay and Cancellation Dataset 2019–2023](https://www.kaggle.com/datasets/patrickzel/flight-delay-and-cancellation-dataset-2019-2023)
- **Demo Dataset**: `data/reduced_flights_dataset_sample.csv` (stratified sample, ready for quick runs)
- **Data Preparation Script**: [`data/reducing_flights_dataset_modified.py`](./data/reducing_flights_dataset_modified.py)  
  → Uses **Python + pandas** for stratified sampling to preserve airline, year, and month distributions
- **Details**: See [`data/README.txt`](./data/README.txt)

---

### 🏃‍♂️ How to Run
1. **Clone the repository**
   ```bash
   git clone https://github.com/soaer01/Airline-Data-Warehouse-Power-BI-Analytics.git
   
2. **Load Data**
   - Use [`data/reduced_flights_dataset_sample.csv`](./data/reduced_flights_dataset_sample.csv) for a quick demo.
   - Or run [`data/reducing_flights_dataset_modified.py`](./data/reducing_flights_dataset_modified.py) on the full Kaggle dataset to generate your own sample.

3. **Execute SQL Scripts**
   Run the scripts in the `sql/` folder in the following order to set up the database and warehouse:
   - `01_flight_schema.sql`
   - `02_ELT_ETL.sql`
   - `03_OLAP.sql`
   - `04_MOLAP.sql`
   - `05_Indexing_Partitioning.sql`
   - `06_Join_explain_examples.sql`

4. **Open Power BI**
   - Load the dashboard file: [`powerbi/Flights_Dashboard.pbix`](./powerbi/Flights_Dashboard.pbix)
   - Connect to your local PostgreSQL instance or import the CSV directly.---

---

### 📂 Project Structure

```text
Airline Data Warehouse & Power BI Analytics/
├── data/
│   ├── README.txt
│   ├── reduced_flights_dataset_sample.csv          # Demo dataset
│   └── reducing_flights_dataset_modified.py        # Sampling script
├── docs/
│   ├── Airline Performance Analytics Overview.pdf
│   ├── Insight Report.pdf
│   └── Optimization Report.pdf
├── extras/
│   ├── After Optimization/    (query plans after optimization)
│   ├── Before Optimization/   (query plans before optimization)
│   ├── JoinPerformance queries/ (hash, merge, nested loop examples)
│   ├── MOLAP query/
│   ├── OLAP queries/
│   ├── all_indexes_used.sql
│   └── Performance_Optimization_Improvement.PNG
├── powerbi/
│   ├── Advanced_DAX_Measure.txt
│   ├── DAX_Measures.txt
│   └── Flights_Dashboard.pbix
├── screenshots/
│   ├── Page Form/
│   │   ├── Airline_Stats.PNG
│   │   ├── Business_KPIs.PNG
│   │   ├── Cancellation&Delay.PNG
│   │   └── Detailed_Metrics_Destination-wise.PNG
│   ├── Airline_On_Time_%.PNG
│   ├── Airline_Star_Schema.PNG
│   ├── Avg_Arr&Dep_Delay.PNG
│   ├── Cancelled_Flights.PNG
│   ├── Delay_Causes.PNG
│   ├── Power_BI Data_Model_View.PNG
│   ├── Query_Performance_Optimization.PNG
│   └── Total_Flights.PNG
└── sql/
    ├── 01_flight_schema.sql
    ├── 02_ELT_ETL.sql
    ├── 03_OLAP.sql
    ├── 04_MOLAP.sql
    ├── 05_Indexing_Partitioning.sql
    └── 06_Join_explain_examples.sql
```

---

This project demonstrates **end-to-end analytics expertise**: data modeling, ETL, performance tuning, advanced BI visualization, and actionable business insights.

⭐ **Star this repo if you found it useful!**  
📧 Open to collaborations on **predictive analytics** or **real-time extensions**.

**Built in 2026 | Portfolio Project**

 
