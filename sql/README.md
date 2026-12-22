# SQL Server Ingestion & Watermark Scripts (`sql/`)

Source database: `Cloud_Retail_Data_Lakehouse_v2` (SQL Server on-premises, loaded via T-SQL `BULK INSERT` from the Olist E-Commerce and Marketing Funnel CSV datasets).

## Ordered Execution Sequence

Run the scripts in this exact order on a clean SQL Server instance:

1. [`sql/ingestion/00_create_all_sqlserver_tables_ddl.sql`](ingestion/00_create_all_sqlserver_tables_ddl.sql)
   Creates `Cloud_Retail_Data_Lakehouse_v2`, all `12` tables (`8` Olist Store + `1` relational backup `order_reviews` + `2` Marketing Funnel + `etl_bronze_watermark`), `dbo.usp_update_bronze_watermark`, indexes, foreign keys (`WITH NOCHECK` where documented), and the least-privilege `retail_fabric_ro` template.
2. [`sql/ingestion/02_bulk_insert_all_olist_tables.sql`](ingestion/02_bulk_insert_all_olist_tables.sql)
   Dependency-ordered `BULK INSERT` for all `11` CSV files (`1,659,764` historical rows) with staging coercion (`#stg_*`) and end-of-script row parity checks.
3. [`sql/ingestion/etl_bronze_watermark.sql`](ingestion/etl_bronze_watermark.sql)
   Seeds `dbo.etl_bronze_watermark` (`TaskOrder 1..10`), creates `dbo.usp_update_bronze_watermark`, and grants `EXECUTE` to `[retail_fabric_ro]` for the Fabric Incremental Watermark Pipeline.

### Standalone Reference Script
- [`sql/ingestion/01_create_and_load_marketing_funnel.sql`](ingestion/01_create_and_load_marketing_funnel.sql): Standalone Marketing Funnel subset (`dbo.marketing_qualified_leads` + `dbo.closed_deals`) preserved from Phase 1.

## Key Engineering Notes

- **LF vs. CRLF Line Endings:** Nine CSV files use Unix LF (`ROWTERMINATOR = '0x0a'`), whereas `product_category_name_translation.csv` and `olist_order_reviews_dataset.csv` use Windows CRLF (`ROWTERMINATOR = '\r\n'`).
- **Staging Tables (`#stg_*`):** Used where CSV columns need safe coercion (`'True'`/`'False'` → `BIT`, `'2000.0'` → `INT`, empty strings → `NULL`) or where the target table appends a `loaded_at` watermark column (`SYSUTCDATETIME()`).
- **Intentional FK Boundaries:**
  - `dbo.products.product_category_name` uses `WITH NOCHECK` because two categories (`pc_gamer` and `portateis_cozinha_e_preparadores_de_alimentos`) exist in `products` without rows in the translation CSV.
  - `dbo.closed_deals.seller_id` intentionally omits a FK to `dbo.sellers` because `462` of the `842` won sellers have zero store orders yet (`380` active).
- **Path Adjustment:** Before running on another machine, update `FROM 'D:\Retail-Lakehouse-Platform\datasets\...'` inside the scripts to match your local repository root.
