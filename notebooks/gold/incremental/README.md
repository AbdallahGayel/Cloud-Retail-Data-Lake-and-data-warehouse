# Gold Layer Pipeline Automation (`notebooks/gold/incremental/`)

Headless, **100% Pure Spark SQL (`%%sql`)** Scenario 2 Gold notebooks designed to run automatically inside **`PL_SQLServer_To_ADLS_Bronze_Metadata_Load`** right after **`Run_Silver_Orchestrator`**.

---

## Notebook Inventory

| Notebook | Language | Stage | Output Objects & Columns (Matches Live Lakehouse 100%) |
|---|---|---|---|
| [`NB_Gold_Dimensions_Incremental.ipynb`](NB_Gold_Dimensions_Incremental.ipynb) | **Pure Spark SQL (`%%sql`)** | Stage 1 | `dim_date` (10 cols), `dim_product` (15 cols), `dim_seller` (21 cols), `dim_customer` (14 cols, Hybrid SCD0+SCD2) |
| [`NB_Gold_Facts_Incremental.ipynb`](NB_Gold_Facts_Incremental.ipynb) | **Pure Spark SQL (`%%sql`)** | Stage 2 | `fact_order_items` (18 cols), `fact_orders` (33 cols, `delivery_lead_time_days INT`, 0 fan-out), `fact_marketing_funnel` (25 cols) |
| [`NB_Orchestrate_Gold.ipynb`](NB_Orchestrate_Gold.ipynb) | PySpark DAG + Gate | Orchestrator | Runs Stage 1 -> Stage 2 via `runMultiple` (`concurrency=1`) + enforces PK, SCD2, & GMV parity gate |

> **Why keep `CAST(SUM(...) AS DECIMAL(14,2))` ONLY on `fact_orders` totals?**
> All individual Silver numeric/boolean columns are read directly without redundant `CAST`s. However, Spark SQL widens `SUM(DECIMAL(12,2))` to `DECIMAL(22,2)`, so casting the 4 aggregated totals (`items_gmv`, `freight_total`, `order_gross_total`, `total_payment_value`) to `DECIMAL(14,2)` preserves exact schema parity during `MERGE INTO`.

---

## Fabric Deployment Checklist

1. **Prevent Trial `HTTP 430` Capacity Errors First:**
   - Stop any open interactive Spark notebook sessions in **Monitor**.
   - In **`NB_Orchestrate_Silver`**, lower `CONCURRENCY = 4` to `CONCURRENCY = 1` (or `2`).
2. **Upload Gold Incremental Notebooks:**
   - Import the 3 `.ipynb` files in this folder into Fabric workspace folder **`NBg`**.
   - Attach **`Retail_Analytics_Lakehouse`** as Default Lakehouse on all 3 notebooks.
   - Only **`NB_Orchestrate_Gold`** needs a Parameter Cell (click **`...`** on Section 1 -> **`Toggle parameter cell`**). The two Pure `%%sql` notebooks (`NB_Gold_Dimensions_Incremental` and `NB_Gold_Facts_Incremental`) do not require any parameters.
3. **Run `NB_Orchestrate_Gold` Once:**
   - Populates `gold.fact_orders` (`99,441` rows) via Multi-Source Watermark `MERGE INTO`, keeps all existing dimensions and facts updated incrementally with a `- INTERVAL 1 HOUR` buffer, and passes the Quality Gate.
4. **Wire into `PL_SQLServer_To_ADLS_Bronze_Metadata_Load`:**
   - Add a **Notebook** activity named **`Run_Gold_Orchestrator`** pointing to `NBg/NB_Orchestrate_Gold` (`RUN_VALIDATION = true`).
   - Connect the green **`On success`** arrow from `Run_Silver_Orchestrator` -> `Run_Gold_Orchestrator`.
   - *(Optional)* Add a **Semantic model refresh** activity after `Run_Gold_Orchestrator` targeting `Retail_Analytics_SM` (after updating `Retail_Analytics_SM` schema to remove the legacy `review_document_id` column).
   - Set a **Schedule** (e.g., Daily) and **Save**.

---

## Optional SQL Analytics Endpoint Views (For Power BI / SQL Analysts)

To expose split-payment tender breakdowns or individual review text comments in Power BI without creating a 4th Fact table, open the **SQL Analytics Endpoint** of `Retail_Analytics_Lakehouse` -> **New SQL query**, and run:

```sql
CREATE OR ALTER VIEW gold.vw_order_payments_drilldown AS
SELECT
    p.order_id,
    p.payment_sequential,
    fo.customer_sk,
    fo.purchase_date_key,
    fo.order_status,
    p.payment_type,
    p.payment_installments,
    p.payment_value,
    p.order_payment_row_count,
    p.is_multi_payment_order,
    p.is_zero_value_payment,
    p.is_zero_installment_anomaly,
    p.is_not_defined_type
FROM silver.order_payments p
LEFT JOIN gold.fact_orders fo
    ON p.order_id = fo.order_id;
GO

CREATE OR ALTER VIEW gold.vw_order_reviews_drilldown AS
SELECT
    r.review_id,
    r.order_id,
    fo.customer_sk,
    fo.purchase_date_key,
    CAST(CONVERT(VARCHAR(8), r.review_creation_date, 112) AS INT) AS review_creation_date_key,
    fo.order_status,
    fo.is_late_delivery,
    r.review_score,
    r.review_comment_title,
    r.review_comment_message,
    r.has_comment_text,
    r.is_negative_review,
    r.review_response_hours,
    r.review_creation_date,
    r.review_answer_timestamp
FROM silver.order_reviews r
LEFT JOIN gold.fact_orders fo
    ON r.order_id = fo.order_id;
GO
```
