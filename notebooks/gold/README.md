# Gold Layer Dimensional Model Notebooks (`notebooks/gold/`)

This directory contains the Fabric-ready **100% Pure Spark SQL (`%%sql`)** Silver-to-Gold dimensional modeling notebooks executed inside Microsoft Fabric Spark (`Retail_Analytics_Lakehouse`, kernel `synapse_pyspark`), aligned 100% with **Scenario 2 (4 Conformed Dimensions + 3 Balanced Facts + 2 Optional Drill-Down Views)**.

> **Interactive Guides:**
> - [`docs/portal/Business_and_Gold_Blueprint_AR.html`](../../docs/portal/Business_and_Gold_Blueprint_AR.html) ([`EN`](../../docs/portal/Business_and_Gold_Blueprint_EN.html))
> - [`docs/portal/Gold_SCD2_Master_Guide_AR.html`](../../docs/portal/Gold_SCD2_Master_Guide_AR.html) — SCD Type 2, Spark SQL vs Synapse Case Study, and `customers` key lifecycle.

---

## Adopted Architecture: Scenario 2 (4 Conformed Dimensions + 3 Core Facts + 2 Views)

| Order | Notebook | Engine | Output Objects | Two Spark SQL Methods Included |
|---:|---|---|---|---|
| **1** | [`01_NB_Gold_Dimensions.ipynb`](01_NB_Gold_Dimensions.ipynb) | Pure Spark SQL (`%%sql`) | `gold.dim_date`, `gold.dim_product`, `gold.dim_seller`, `gold.dim_customer` (**SCD Type 2**) | **Method 1:** `CREATE OR REPLACE TABLE ... USING DELTA AS ...` (CTAS)<br>**Method 2:** `CREATE TABLE IF NOT EXISTS (...) USING DELTA` + `TEMP VIEW` + `MERGE INTO` |
| **2** | [`02_NB_Gold_Facts_Scenario2.ipynb`](02_NB_Gold_Facts_Scenario2.ipynb) | Pure Spark SQL (`%%sql`) | `gold.fact_orders`, `gold.fact_order_items`, `gold.fact_marketing_funnel` + Views (`vw_order_payments_drilldown`, `vw_order_reviews_drilldown`) | **Method 1:** `CREATE OR REPLACE TABLE ... USING DELTA AS ...` (CTAS)<br>**Method 2:** `CREATE TABLE IF NOT EXISTS (...) USING DELTA` + `TEMP VIEW` + `MERGE INTO` |
| **3** | [`03_NB_Gold_Validation_and_Smoke_Tests.ipynb`](03_NB_Gold_Validation_and_Smoke_Tests.ipynb) | Pure Spark SQL (`%%sql`) | Row counts, duplicate PK/SK checks, SCD2 non-overlap check, orphan FK checks, financial parity, and 5 BI queries | Read-only SQL checks & smoke tests |
| **4** | [`04_NB_E2E_Reconciliation_Gate.ipynb`](04_NB_E2E_Reconciliation_Gate.ipynb) | PySpark + Spark SQL | End-to-End Acceptance Gate: Silver PK (`11/11`), Silver->Gold grain & financial parity, SCD2 overlaps/orphans, Dataset Scope (`2016–2018` Baseline vs `2019–2026` Simulator), Streaming & Quarantine summary | Read-only E2E acceptance suite |

---

## Inventory & Target Grain Matrix

| Category | Object | Grain | Expected Rows (Batch) | SCD Strategy / Design Rule |
|---|---|---|---:|---|
| **Dim** | `gold.dim_date` | `date_key` (`yyyyMMdd`) | `5,479` | Continuous calendar spine (`2016-01-01` → `2030-12-31`, no gaps) |
| **Dim** | `gold.dim_product` | `product_id` | `32,951` | SCD Type 1 with `[\r\n\t]+` cleanup, `LEFT JOIN` translation, `'unclassified'` |
| **Dim** | `gold.dim_seller` | `seller_id` | `3,095` | SCD Type 1 + folded geo centroids + deduplicated `closed_deals` (`0` fan-out) |
| **Dim** | `gold.dim_customer` | `(customer_unique_id, effective_from)` | `~96,355` | **Hybrid SCD0 + SCD2** (`first_order_at` Type 0; ZIP/city/state Type 2) + folded geo |
| **Fact** | `gold.fact_orders` | `order_id` | `99,441` | Consolidated Orders + SLA + Agg Payments (`primary_payment_type`) + Agg Reviews + Point-in-Time `customer_sk` |
| **Fact** | `gold.fact_order_items` | `(order_id, order_item_id)` | `112,650` | Exact `DECIMAL(12,2)` GMV (`R$ 13.59M`) & Freight (`R$ 2.25M`) + Point-in-Time `customer_sk` |
| **Fact** | `gold.fact_marketing_funnel` | `mql_id` | `8,000` | Isolated B2B funnel (`8,000` MQLs → `842` deals → `380` active sellers), linked to `dim_date` & `dim_seller` |
| **View** | `gold.vw_order_payments_drilldown` | `(order_id, payment_sequential)` | `103,886` | Split payment tender drill-down without a 4th Fact table |
| **View** | `gold.vw_order_reviews_drilldown` | `(review_id, order_id)` | `99,224` | Review score & comment drill-down without a 4th Fact table |

---

## How to Run in Microsoft Fabric (`Retail_Analytics_Lakehouse`)
Each code cell contains **exactly one Spark SQL (`%%sql`) statement** (preventing multi-statement parser errors on `;`):
1. **Method 1 (`CREATE OR REPLACE TABLE`)** for clean initial Batch builds or SQL comparison.
2. **Method 2 (`CREATE TABLE IF NOT EXISTS` + `TEMP VIEW` + `MERGE INTO`)** for explicit schema contracts & Incremental upserts (including 2-Pass SCD2 `MERGE` on `gold.dim_customer`).
3. Both methods are **100% idempotent**, so running Method 1 cells only, Method 2 cells only, or clicking **Run All** (`01` → `02` → `03`) is safe.
