# Retail Lakehouse Platform — Hybrid Medallion Architecture

[![SQL Server](https://img.shields.io/badge/SQL_Server-10_Tables-0F766E?style=flat-square)](sql/)
[![MongoDB](https://img.shields.io/badge/MongoDB_8.3-99%2C224_BSON_Docs_(TLS)-059669?style=flat-square)](src/ingestion/mongodb_reviews_loader.py)
[![Microsoft Fabric](https://img.shields.io/badge/Microsoft_Fabric-Spark_%2B_Data_Pipeline-2563EB?style=flat-square)](pipelines/)
[![ADLS Gen2](https://img.shields.io/badge/ADLS_Gen2-Canonical_Bronze-065F46?style=flat-square)](docs/architecture/ARCHITECTURE_BASELINE.md)
[![ClickHouse Cloud](https://img.shields.io/badge/ClickHouse_Cloud-Serving_Gate-D97706?style=flat-square)](docs/decisions/ADR-002-clickhouse-cloud.md)

[![Live Portal EN](https://img.shields.io/badge/Live_Interactive_Portal-English-0C2340?style=for-the-badge&logo=githubpages&logoColor=white)](https://abdallahgayel.github.io/Cloud-Retail-Data-Lake-and-data-warehouse/)
[![Live Portal AR](https://img.shields.io/badge/البوابة_التفاعلية-عربي_مصري-0A7E5C?style=for-the-badge)](https://abdallahgayel.github.io/Cloud-Retail-Data-Lake-and-data-warehouse/Retail_Lakehouse_Platform_Portal_AR.html)
[![Source Datasets](https://img.shields.io/badge/Datasets_Release-Olist_ZIPs-FF6B00?style=for-the-badge&logo=github&logoColor=white)](https://github.com/AbdallahGayel/Cloud-Retail-Data-Lake-and-data-warehouse/releases/tag/datasets-v1.0)

> **Quick Launch:** Explore the full 3D architecture walkthrough, SQL/MongoDB scripts, PySpark Medallion & SCD2 notebooks, streaming simulator, and governance story in the [**Live Interactive Portal (EN)**](https://abdallahgayel.github.io/Cloud-Retail-Data-Lake-and-data-warehouse/) or [**البوابة التفاعلية (AR)**](https://abdallahgayel.github.io/Cloud-Retail-Data-Lake-and-data-warehouse/Retail_Lakehouse_Platform_Portal_AR.html).

An enterprise-inspired **Hybrid Retail Data Lakehouse** built on **Azure Data Lake Storage Gen2 (ADLS Gen2)** as the canonical physical store, **Microsoft Fabric** as the managed Spark/Pipeline/OneLake analytics lane, and **ClickHouse Cloud** (compatibility-gated) as the primary OLAP serving warehouse.

> **Honest Engineering Boundaries ([`ADR-005`](docs/decisions/ADR-005-phased-delta-execution-and-iceberg-poc.md)):** This repository separates **Phase 1 Implemented MVP** (`SQL Server + MongoDB TLS + Simulator` -> `Fabric Gateway/Eventstream` -> **ADLS Gen2 Canonical Bronze (`Parquet/JSON`)** -> **OneLake Zero-Copy Shortcut** -> **Fabric Managed Delta Lake (`11/11` Silver + `Scenario 2` Gold SCD2 + `gov.*`/`ops.*` + `6-page / 155-visual` Power BI PBIP)**) from **Phase 2 Compatibility & Benchmark Gates** (`Apache Iceberg v2` on ADLS Gen2 Silver/Gold + `ClickHouse Cloud` direct Iceberg vs. selective `MergeTree` serving).

---

## Architecture Overview

![Retail Lakehouse Hybrid Architecture](docs/architecture/diagrams/Retail_Lakehouse_Hybrid_Architecture_Visual.png)

- Interactive documentation portals (EN/AR): [**Live GitHub Pages Portal**](https://abdallahgayel.github.io/Cloud-Retail-Data-Lake-and-data-warehouse/) · Source HTMLs: [`docs/portal/`](docs/portal/)
- Detailed technical swimlane diagram: [`hybrid_lakehouse_architecture.png`](docs/architecture/diagrams/hybrid_lakehouse_architecture.png) · Editable sources: [`hybrid_lakehouse_architecture.svg`](docs/architecture/diagrams/hybrid_lakehouse_architecture.svg) · [`HYBRID_TARGET_ARCHITECTURE.mmd`](docs/architecture/diagrams/HYBRID_TARGET_ARCHITECTURE.mmd)
- Architecture baseline & ADRs: [`ARCHITECTURE_BASELINE.md`](docs/architecture/ARCHITECTURE_BASELINE.md) · [`DECISION_PRECEDENCE.md`](docs/architecture/DECISION_PRECEDENCE.md) · [`docs/decisions/`](docs/decisions/)
- Preserved legacy planning artifacts (7 Nov 2026): [`LEGACY_README_2026-11-07.md`](docs/reference/LEGACY_README_2026-11-07.md) · [`Blueprint_Digram.png`](docs/reference/diagrams/Blueprint_Digram.png) · [`Cloud Retail Data Lakehouse Architecture.png`](docs/reference/diagrams/Cloud%20Retail%20Data%20Lakehouse%20Architecture.png)

### Non-Negotiable Platform Decisions
- **ADLS Gen2 (`retail-lakehouse`) is canonical:** Bronze/Silver/Gold data lives on ADLS Gen2; OneLake shortcuts expose canonical ADLS paths inside Fabric without mirroring the full lakehouse.
- **ClickHouse Cloud is the primary OLAP query engine:** Direct Iceberg reads come first; selective MergeTree tables are materialized only where benchmarks justify the storage cost ([`ADR-002`](docs/decisions/ADR-002-clickhouse-cloud.md)).
- **Fabric Warehouse & Trino are excluded** from the MVP; **Flink, Airflow, and DataHub** remain deferred until justified ([`ADR-003`](docs/decisions/ADR-003-fabric-scope-and-bi.md), [`ADR-004`](docs/decisions/ADR-004-tool-disposition-and-modeling.md)).

---

## What Has Been Implemented & Verified

1. **On-Premises Relational Store (`Cloud_Retail_Data_Lakehouse_v2`, SQL Server):**
   - Created and loaded 10 tables covering Olist E-Commerce (`customers`, `orders`, `order_items`, `order_payments`, `products`, `sellers`, `product_category_name_translation`, `dim_geolocation`) and the Olist Marketing Funnel (`marketing_qualified_leads` + `closed_deals` via [`01_create_and_load_marketing_funnel.sql`](sql/ingestion/01_create_and_load_marketing_funnel.sql)).
2. **Semi-Structured Document Store (`retail_reviews.order_reviews`, MongoDB 8.3):**
   - Transformed `99,224` customer order reviews into nested BSON documents (`comment.*`, `timestamps.*`, `source_lineage.*`) using the idempotent loader [`mongodb_reviews_loader.py`](src/ingestion/mongodb_reviews_loader.py) (9/9 unit tests passing).
   - Configured local self-signed TLS (`preferTLS` + `Cert:\LocalMachine\Root` via [`setup_mongodb_tls.ps1`](scripts/setup_mongodb_tls.ps1)) and `SCRAM-SHA-256` read credentials for Fabric Gateway connectivity.
3. **Hybrid Metadata-Driven Fabric Pipeline -> ADLS Gen2 Bronze:**
   - Registered an **On-Premises Data Gateway** in Microsoft Fabric (`dev_env` workspace) and enabled gateway usage on the destination ADLS Gen2 connection.
   - Deployed [`PL_SQLServer_To_ADLS_Bronze_Metadata_Load`](pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json): sequential `Lookup` + `ForEach` loads all 10 SQL tables as Parquet (`snappy`, `VertiParquet`), followed by `Copy_MongoDB_Reviews_To_Bronze` exporting nested JSON (`setOfObjects`) to `retail-lakehouse/bronze/`.
4. **OneLake Shortcut, Silver Delta Lake & Incremental Watermarking (`Retail_Analytics_Lakehouse`):**
   - Linked ADLS Gen2 `bronze/` into Fabric Lakehouse via a zero-copy **OneLake Shortcut**.
   - Authored **11/11** Bronze-to-Silver PySpark Delta notebooks ([`notebooks/silver/`](notebooks/silver/)) plus the full **Incremental Silver** suite ([`notebooks/silver/incremental/`](notebooks/silver/incremental/)): **7 True Incremental `Delta MERGE INTO` notebooks** + **4 Dynamic Snapshot notebooks**, coordinated by `NB_Orchestrate_Silver` (`CONCURRENCY = 2`) and SQL Server watermark metadata ([`sql/ingestion/etl_bronze_watermark.sql`](sql/ingestion/etl_bronze_watermark.sql)).
5. **Gold Star Schema (Scenario 2: Batch + Incremental, SCD Type 2):**
   - Implemented Gold Dimensions, Scenario-2 Facts (`4 Conformed Dimensions + 3 Core Facts + 2 Drill-Down Views`), Validation/Smoke Tests, and the E2E Acceptance Gate ([`04_NB_E2E_Reconciliation_Gate.ipynb`](notebooks/gold/04_NB_E2E_Reconciliation_Gate.ipynb)) plus Incremental Gold notebooks & orchestrator ([`notebooks/gold/incremental/`](notebooks/gold/incremental/)).
6. **Real-Time Retail Event Simulator (`src/simulator/`):**
   - Built [`retail_event_producer.py`](src/simulator/retail_event_producer.py) (`20/20` unit tests passing in [`tests/`](tests/)) generating Olist order-lifecycle events (`Event Contract v1.0`) to **Microsoft Fabric Eventstream** (Event Hubs protocol), local OLTP (**SQL Server + MongoDB**), or dual-path (`--target both`), with historical backfill (`2019–2026`) and `--chaos-rate` quarantine testing.
7. **Data Governance, Observability & Power BI PBIP (`notebooks/governance/`, `powerbi/`):**
   - Implemented [`NB_Gov_Catalog_and_Glossary.ipynb`](notebooks/governance/NB_Gov_Catalog_and_Glossary.ipynb) (`gov.*` domains, assets, column catalog, business glossary, lineage) and [`NB_Ops_Monitoring_Collector.ipynb`](notebooks/governance/NB_Ops_Monitoring_Collector.ipynb) (`ops.*` pipeline audit, table/column inventory, Bronze file monitor, Delta operation trace).
   - Configured Fabric **OneLake Security** domain roles, **Promoted** endorsements, and a 7-stage **Medallion Task Flow**.
   - Built the code-generated **Power BI Project (PBIP)** monitoring & governance dashboard ([`powerbi/de_monitoring_governance/`](powerbi/de_monitoring_governance/)): **`13` semantic tables, `48` DAX measures, `9` acyclic relationships, `6` report pages (`155` visuals, `0` overlaps)**, validated by [`validate_pbip.py`](powerbi/de_monitoring_governance/scripts/validate_pbip.py).

---

## Dataset Scope Reference (`Baseline 2016–2018` vs `Combined + Simulator 2016–2026`)

Metrics across docs and portals belong to one of two explicitly bounded scopes (audited by [`04_NB_E2E_Reconciliation_Gate.ipynb`](notebooks/gold/04_NB_E2E_Reconciliation_Gate.ipynb)):

| Dataset Scope | Period | Orders | Order Line Items | Product GMV | Gold `dim_customer` (SCD2) |
|---|---|---:|---:|---:|---:|
| **Olist Historical Baseline** | `2016–2018` | `99,441` | `112,650` | `R$ 13.59M` | `96,355` (`259` historical versions) |
| **Combined Live + Simulator Backfill** | `2016–2026` | `103,446` | `117,386` | `R$ 14.18M` | `100,360` (`831` historical versions) |

---

## Silver Layer Inventory (11 Entities)

Baseline table profile below reflects the **Olist Historical Baseline (`2016–2018`)** before simulator backfill increments; incremental notebooks add `2019–2026` simulator rows via `MERGE INTO`.

| # | Target Silver Table | Source System | Bronze Format | Baseline Input Rows | Baseline Curated Rows | Incremental Mode & Quality Rules | Status |
|---:|---|---|---|---:|---:|---|---|
| 1 | `silver.geolocation_zip_reference` | SQL Server (`dbo.dim_geolocation`) | Parquet | 1,000,163 | 19,015 (+29 quar.) | Dynamic Snapshot · Brazil bbox + centroid dedup + `_quarantine` | Verified (Baseline + Incr. Suite) |
| 2 | `silver.sellers` | SQL Server (`dbo.sellers`) | Parquet | 3,095 | 3,095 | Dynamic Snapshot · Normalized city/state & ZIP validation | Verified (Baseline + Incr. Suite) |
| 3 | `silver.customers` | SQL Server (`dbo.customers`) | Parquet | 99,441 | 99,441 | **True `MERGE INTO`** (`customer_id`) + `customer_unique_id` (96,096) | Verified (`MERGE` + Baseline) |
| 4 | `silver.orders` | SQL Server (`dbo.orders`) | Parquet | 99,441 | 99,441 | **True `MERGE INTO`** (`order_id`) · Native timestamps, SLA & chronology flags | Verified (`MERGE` + Baseline) |
| 5 | `silver.order_items` | SQL Server (`dbo.order_items`) | Parquet | 112,650 | 112,650 | **True `MERGE INTO`** (`order_id, order_item_id`) · `DECIMAL(12,2)`, `line_total_amount` | Verified (`MERGE` + Baseline) |
| 6 | `silver.products` | SQL Server (`dbo.products`) | Parquet | 32,951 | 32,951 | Dynamic Snapshot · Explicit `NULL` categories (610), null dim flags (6) | Verified (SQL Endpoint + Incr.) |
| 7 | `silver.product_category_name_translation` | SQL Server (`dbo.product_category_name_translation`) | Parquet | 71 | 71 | Dynamic Snapshot · Trims keys; documents 2 unmapped categories (`73` vs `71`) | Verified (Baseline + Incr. Suite) |
| 8 | `silver.marketing_qualified_leads` | SQL Server (`dbo.marketing_qualified_leads`) | Parquet | 8,000 | 8,000 | **True `MERGE INTO`** (`mql_id`) · Typed `first_contact_date`, `1,159` unknown origin | Verified (`MERGE` + Baseline) |
| 9 | `silver.closed_deals` | SQL Server (`dbo.closed_deals`) | Parquet | 842 | 842 | **True `MERGE INTO`** (`mql_id`) · Active (380) vs onboarding (462) sellers | Verified (`MERGE` + Baseline) |
| 10 | `silver.order_reviews` | MongoDB (`retail_reviews.order_reviews`) | JSON (BSON) | 99,224 | 99,224 | **True `MERGE INTO`** (`review_id, order_id`) · Nested BSON flatten + fan-out shield | Verified (`MERGE` + Baseline) |
| 11 | `silver.order_payments` | SQL Server (`dbo.order_payments`) | Parquet | 103,886 | 103,886 | **True `MERGE INTO`** (`order_id, payment_sequential`) · `DECIMAL(12,2)`, anomaly flags | Verified (`MERGE` + Baseline) |

Detailed cell & table notes: [`notebooks/silver/README.md`](notebooks/silver/README.md)

---

## Repository Structure

```text
Retail-Lakehouse-Platform/
├── README.md                                  # Project overview & live implementation status
├── .env.example                               # Safe environment variable placeholders (no secrets)
├── .gitignore                                 # Excludes raw CSVs, secrets, certs, caches & local workspace
├── .github/workflows/deploy-portal.yml        # Automated GitHub Pages deployment for docs/portal/
├── requirements.txt                           # Python dependencies (pymongo)
├── docs/
│   ├── architecture/
│   │   ├── ARCHITECTURE_BASELINE.md           # Authoritative hybrid lakehouse baseline
│   │   ├── DECISION_PRECEDENCE.md             # Document precedence & diagram governance
│   │   └── diagrams/                          # Architecture sources (.mmd, .svg, .png)
│   ├── decisions/                             # Accepted ADRs (ADR-001 through ADR-004)
│   ├── operations/                            # Fabric workspace & continuity register
│   ├── portal/                                # Bilingual (EN/AR) Business & Project Journey web portals
│   ├── reference/                             # Preserved blueprint, legacy 2026-11-07 README & diagrams/
│   └── standards/                             # Naming, testing, DoD, and cost guardrails
├── notebooks/
│   ├── silver/                                # 11 Fabric PySpark Bronze -> Silver notebooks + incremental/
│   ├── gold/                                  # Fabric Spark SQL Silver -> Gold Star Schema + incremental/
│   └── governance/                            # Governance catalog/glossary & Ops observability notebooks
├── pipelines/                                 # Sanitized Fabric Data Pipeline template + guide
├── powerbi/de_monitoring_governance/          # Code-generated PBIP dashboard (13 tables, 48 DAX, 6 pages, 155 visuals)
├── scripts/
│   ├── setup_mongodb_tls.ps1                  # Local TLS setup helper for MongoDB <-> Fabric Gateway
│   └── mongodb/                               # Idempotent MongoDB DDL, live-export & user mongosh scripts
├── sql/                                       # SQL Server DDL, BULK INSERT & incremental watermark scripts
├── src/
│   ├── ingestion/                             # Python MongoDB nested-BSON reviews loader
│   └── simulator/                             # Python Retail Event Producer (Eventstream + OLTP dual-path)
└── tests/                                     # Unit tests for MongoDB loader & streaming simulator
```

---

## Quickstart & Local Verification (Windows PowerShell)

### 1. Python Environment & Unit Tests
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

### 2. Dry-Run MongoDB Reviews Loader (No Database Write Required)
```powershell
Copy-Item .env.example .env
# Edit .env with local dataset paths and MongoDB URI (never commit .env)
python -m src.ingestion.mongodb_reviews_loader --csv .\datasets\Olist-Store\olist_order_reviews_dataset.csv --dry-run
```

### 3. Fabric Pipeline Import & On-Premises MongoDB TLS
- Follow [`pipelines/README.md`](pipelines/README.md) to replace connection GUID placeholders inside [`PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json`](pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json).
- If connecting local MongoDB 8.x through the Microsoft Fabric On-Premises Data Gateway, run [`scripts/setup_mongodb_tls.ps1`](scripts/setup_mongodb_tls.ps1) in an elevated PowerShell session.

---

## Roadmap

- [x] Complete and verify **11/11 Silver coverage** + incremental Bronze/Silver/Gold pipelines & orchestrators.
- [x] Build the **Gold Star Schema** (Dimensions, Facts Scenario 2, SCD Type 2, validation & smoke tests).
- [x] Build the **Python Retail Event Simulator** (`Eventstream` + OLTP dual-path) and **Governance / Observability** lakehouse layer (`gov.*` & `ops.*`).
- [x] Build the **Power BI DE Monitoring & Governance PBIP** dashboard (`6` pages, `155` visuals, `48` DAX measures, `13` tables, `validate_pbip.py`).
- [ ] Run live execution & benchmark gate (`ADR-005` Phase 2): validate **Apache Iceberg v2** on ADLS Gen2 + **ClickHouse Cloud** direct Iceberg querying vs. selective native `MergeTree` materialization.
- [ ] Publish executive retail & funnel **Power BI** business dashboards on top of the Gold Star Schema.
