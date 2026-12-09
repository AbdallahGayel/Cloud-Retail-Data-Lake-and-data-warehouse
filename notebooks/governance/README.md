# Governance & Data Engineering Observability (`notebooks/governance/`)

Two production-ready PySpark notebooks implementing **Native Fabric Governance (`gov.*`)** and **Data Engineering Observability / Tracing (`ops.*`)** on top of **`Retail_Analytics_Lakehouse`**, aligned with the live Step 1 setup in Microsoft Fabric (`Retail Lakehouse Platform`).

---

## 1. Alignment with Step 1 (Microsoft Fabric UI)

Because Tenant-level **Domains**, **Tags**, and **Certified / Master data** endorsements are locked to the Fabric Tenant Admin on the DEPI Trial workspace, governance is enforced in two complementary layers:

1. **Access Control & Endorsement (Completed Live in Fabric UI — Step 1):**
   - **4 `OneLake security` Read Roles** on `Retail_Analytics_Lakehouse`:
     - `DomainCommercialSalesRO`: `gold/fact_orders`, `gold/fact_order_items`, `gold/dim_product`, `gold/dim_date`
     - `DomainCRMCustomerRO`: `gold/dim_customer`
     - `DomainOpsFulfillmentRO`: `gold/fact_orders`, `gold/dim_seller`, `silver/order_lifecycle_events`
     - `DomainB2BMarketingRO`: `gold/fact_marketing_funnel`, `gold/dim_seller`
   - **Endorsement & Task Flow:** `Promoted` endorsement and detailed descriptions applied to `Retail_Analytics_Lakehouse`, `PL_SQLServer_To_ADLS_Bronze_Metadata_Load`, `ES_Retail_Order_Lifecycle`, and `Retail_Analytics_SM`, plus the **Medallion** Workspace Task Flow.
2. **Metadata Catalog, Business Glossary & Observability (Step 2 — This Folder):**
   - `NB_Gov_Catalog_and_Glossary.ipynb` populates the `gov.*` schema (multi-domain catalog, 25 bilingual EN/AR KPIs & terms, column-level lineage, and PII candidate detection).
   - `NB_Ops_Monitoring_Collector.ipynb` populates the `ops.*` schema (table/view row & column counts, Bronze ADLS file counts/sizes, `DESCRIBE HISTORY` Delta commit traces, cross-layer parity/SCD2 checks, and `platform_health_score`).

---

## 2. Notebook & Lakehouse Object Inventory

| Notebook | Target Schema | Objects Created | Purpose |
|---|---|---|---|
| [`NB_Gov_Catalog_and_Glossary.ipynb`](NB_Gov_Catalog_and_Glossary.ipynb) | `gov` | **5 Delta Tables:** `gov.dim_business_domain`, `gov.dim_data_asset`, `gov.dim_business_glossary`, `gov.bridge_glossary_column_lineage`, `gov.dim_column_catalog`<br>**2 Spark Views:** `gov.vw_domain_governance_summary`, `gov.vw_glossary_full_lineage` | Multi-domain catalog aligned with the 4 `Domain*RO` OneLake Security roles, 25 approved retail KPIs (`GLS-001`..`GLS-025`), column lineage, and PII candidate flags. |
| [`NB_Ops_Monitoring_Collector.ipynb`](NB_Ops_Monitoring_Collector.ipynb) | `ops` | **5 Delta Tables:** `ops.fact_table_inventory_snapshot`, `ops.fact_column_schema_snapshot`, `ops.fact_bronze_file_inventory`, `ops.fact_delta_operation_trace`, `ops.fact_pipeline_run_audit`<br>**4 Spark Views:** `ops.vw_latest_table_inventory`, `ops.vw_latest_layer_summary`, `ops.vw_recent_trace_events`, `ops.vw_governed_asset_monitor` | Collects row/column/storage counts across all layers (`Bronze`, `Bronze Stream`, `Silver`, `Silver Quarantine`, `Gold`, `Governance`, `Operations`), Delta commit traces (`MERGE INTO`), and platform health score (`0–100`). |

> **Safety Default:** Both notebooks inspect `bronze`, `bronze_stream`, `silver`, and `gold` **strictly read-only**. In `NB_Gov_Catalog_and_Glossary.ipynb`, `APPLY_TABLE_COMMENTS = False` by default so no `COMMENT ON TABLE` or `TBLPROPERTIES` changes occur unless explicitly enabled.

---

## 3. Microsoft Fabric Deployment Checklist

1. **Create Folder & Upload Notebooks:**
   - Inside **`Retail Lakehouse Platform`**, create a workspace folder named **`NBgov`** (keeping governance & ops isolated from `NBs` and `NBg`).
   - Import both notebooks:
     - `NB_Gov_Catalog_and_Glossary.ipynb`
     - `NB_Ops_Monitoring_Collector.ipynb`
2. **Attach Default Lakehouse & Configure Parameter Cells:**
   - On both notebooks, attach **`Retail_Analytics_Lakehouse`** as the **Default Lakehouse**.
   - On **Section 1** of each notebook, verify the **Parameters** toggle (`...` -> *Toggle parameter cell*) is active.
3. **Run Order (Important):**
   - Run **`NB_Gov_Catalog_and_Glossary`** first (`Run all`) so `gov.dim_data_asset` and `gov.dim_business_domain` exist.
   - Run **`NB_Ops_Monitoring_Collector`** second (`Run all`) so all 5 `ops.*` Delta tables and all 4 `ops.vw_*` views (including `ops.vw_governed_asset_monitor`) are created cleanly.
4. **Optional Pipeline Automation (`PL_SQLServer_To_ADLS_Bronze_Metadata_Load`):**
   - Add a **Notebook** activity named **`Run_Ops_Monitoring_Collector`** after **`Run_Gold_Orchestrator`** (`On completion` or `On success`).
   - Point it to `NBgov/NB_Ops_Monitoring_Collector` and pass parameters:
     - `COLLECTION_TRIGGER` = `"SCHEDULED_PIPELINE"`
     - `PIPELINE_RUN_ID` = `@pipeline().RunId`

---

## 4. SQL Analytics Endpoint Verification & Power BI Readiness (For Step 3)

In Microsoft Fabric, **Spark SQL views (`gov.vw_*`, `ops.vw_*`)** work inside Spark notebooks, while **Power BI / SQL Analytics Endpoint** queries the **Delta tables (`ops.fact_*`, `gov.dim_*`, `gov.bridge_*`)** directly or uses T-SQL views created in the Lakehouse SQL Analytics Endpoint.

After running both notebooks in Fabric, open **`Retail_Analytics_Lakehouse` -> SQL analytics endpoint -> New SQL query** and verify the Delta tables (and optionally materialize T-SQL views):

```sql
-- 1) Quick row/column inventory check from the latest ops snapshot
WITH latest_inv AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY full_name ORDER BY snapshot_ts DESC) AS rn
    FROM ops.fact_table_inventory_snapshot
)
SELECT medallion_layer,
       SUM(CASE WHEN object_type = 'TABLE' THEN 1 ELSE 0 END) AS tables,
       SUM(CASE WHEN object_type = 'VIEW'  THEN 1 ELSE 0 END) AS views,
       SUM(CASE WHEN object_type = 'TABLE' THEN COALESCE(row_count, 0) ELSE 0 END) AS total_rows,
       SUM(column_count) AS total_columns,
       ROUND(SUM(COALESCE(size_mb, 0)), 2) AS total_mb
FROM latest_inv
WHERE rn = 1
GROUP BY medallion_layer
ORDER BY medallion_layer;

-- 2) Multi-domain governance & glossary summary
SELECT d.domain_id,
       d.domain_name,
       d.onelake_security_role,
       COUNT(DISTINCT a.asset_id) AS governed_assets,
       COUNT(DISTINCT g.term_id)  AS glossary_terms
FROM gov.dim_business_domain d
LEFT JOIN gov.dim_data_asset a        ON d.domain_id = a.domain_id
LEFT JOIN gov.dim_business_glossary g ON d.domain_id = g.domain_id
GROUP BY d.domain_id, d.domain_name, d.onelake_security_role
ORDER BY d.domain_id;

-- 3) Latest run audit & platform health score
SELECT TOP 10
       snapshot_date_key,
       collection_trigger,
       status,
       platform_health_score,
       total_tables,
       total_views,
       total_rows_all_tables,
       total_quarantine_rows,
       financial_parity_passed,
       scd2_integrity_passed,
       duration_seconds
FROM ops.fact_pipeline_run_audit
ORDER BY run_started_at DESC;
```
