/* ============================================================================
   02_bulk_insert_all_olist_tables.sql
   Complete Dependency-Ordered BULK INSERT for All 11 Olist CSV Datasets

   Database : Cloud_Retail_Data_Lakehouse_v2
   Prereq   : Run 00_create_all_sqlserver_tables_ddl.sql first.
   CSV Path : Replace 'D:\Retail-Lakehouse-Platform\datasets\...' if running
              on another workstation.

   Verified CSV Line Endings:
     - CRLF (\r\n) : product_category_name_translation.csv,
                     olist_order_reviews_dataset.csv
     - LF   (0x0a) : All other 9 Olist & Marketing Funnel CSVs

   NOTE on Staging (#stg_*):
     Tables carrying default `loaded_at` or needing safe type coercion
     ('True'/'False' -> BIT, '2000.0' -> INT, blank numeric -> NULL) load
     into temp `#stg_*` tables first, then insert cleanly into the target.
   ============================================================================ */

USE [Cloud_Retail_Data_Lakehouse_v2];
GO

SET NOCOUNT ON;
GO

-- ============================================================================
-- 1) dbo.dim_geolocation (1,000,163 rows · LF 0x0a · Direct BULK INSERT)
-- ============================================================================
TRUNCATE TABLE dbo.dim_geolocation;
BULK INSERT dbo.dim_geolocation
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_geolocation_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);
GO

-- ============================================================================
-- 2) dbo.product_category_name_translation (71 rows · CRLF \r\n · Direct)
-- ============================================================================
DELETE FROM dbo.product_category_name_translation;
BULK INSERT dbo.product_category_name_translation
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\product_category_name_translation.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '\r\n',
    CODEPAGE = '65001',
    TABLOCK
);
GO

-- ============================================================================
-- 3) dbo.products (32,951 rows · LF 0x0a · #stg_products for blank decimals)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_products') IS NOT NULL DROP TABLE #stg_products;
CREATE TABLE #stg_products (
    product_id                 VARCHAR(100) NULL,
    product_category_name      VARCHAR(100) NULL,
    product_name_lenght        VARCHAR(30)  NULL,
    product_description_lenght VARCHAR(30)  NULL,
    product_photos_qty         VARCHAR(30)  NULL,
    product_weight_g           VARCHAR(30)  NULL,
    product_length_cm          VARCHAR(30)  NULL,
    product_height_cm          VARCHAR(30)  NULL,
    product_width_cm           VARCHAR(30)  NULL
);

BULK INSERT #stg_products
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_products_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

DELETE FROM dbo.products;
INSERT INTO dbo.products (
    product_id, product_category_name, product_name_lenght,
    product_description_lenght, product_photos_qty,
    product_weight_g, product_length_cm, product_height_cm, product_width_cm
)
SELECT
    LTRIM(RTRIM(product_id)),
    NULLIF(LTRIM(RTRIM(product_category_name)), ''),
    CAST(TRY_CAST(NULLIF(LTRIM(RTRIM(product_name_lenght)), '') AS DECIMAL(10, 1)) AS INT),
    CAST(TRY_CAST(NULLIF(LTRIM(RTRIM(product_description_lenght)), '') AS DECIMAL(10, 1)) AS INT),
    CAST(TRY_CAST(NULLIF(LTRIM(RTRIM(product_photos_qty)), '') AS DECIMAL(10, 1)) AS INT),
    TRY_CAST(NULLIF(LTRIM(RTRIM(product_weight_g)), '') AS DECIMAL(12, 2)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(product_length_cm)), '') AS DECIMAL(12, 2)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(product_height_cm)), '') AS DECIMAL(12, 2)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(product_width_cm)), '') AS DECIMAL(12, 2))
FROM #stg_products;
DROP TABLE #stg_products;
GO

-- ============================================================================
-- 4) dbo.sellers (3,095 rows · LF 0x0a · Direct BULK INSERT)
-- ============================================================================
DELETE FROM dbo.sellers;
BULK INSERT dbo.sellers
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_sellers_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);
GO

-- ============================================================================
-- 5) dbo.customers (99,441 rows · LF 0x0a · #stg_customers + loaded_at)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_customers') IS NOT NULL DROP TABLE #stg_customers;
CREATE TABLE #stg_customers (
    customer_id              VARCHAR(100)  NULL,
    customer_unique_id       VARCHAR(100)  NULL,
    customer_zip_code_prefix VARCHAR(10)   NULL,
    customer_city            NVARCHAR(100) NULL,
    customer_state           CHAR(2)       NULL
);

BULK INSERT #stg_customers
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_customers_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

DELETE FROM dbo.order_reviews;
DELETE FROM dbo.order_payments;
DELETE FROM dbo.order_items;
DELETE FROM dbo.orders;
DELETE FROM dbo.customers;

INSERT INTO dbo.customers (
    customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state
)
SELECT
    LTRIM(RTRIM(customer_id)),
    LTRIM(RTRIM(customer_unique_id)),
    NULLIF(LTRIM(RTRIM(customer_zip_code_prefix)), ''),
    NULLIF(LTRIM(RTRIM(customer_city)), ''),
    NULLIF(LTRIM(RTRIM(customer_state)), '')
FROM #stg_customers;
DROP TABLE #stg_customers;
GO

-- ============================================================================
-- 6) dbo.orders (99,441 rows · LF 0x0a · #stg_orders for nullable timestamps)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_orders') IS NOT NULL DROP TABLE #stg_orders;
CREATE TABLE #stg_orders (
    order_id                      VARCHAR(100) NULL,
    customer_id                   VARCHAR(100) NULL,
    order_status                  VARCHAR(30)  NULL,
    order_purchase_timestamp      VARCHAR(40)  NULL,
    order_approved_at             VARCHAR(40)  NULL,
    order_delivered_carrier_date  VARCHAR(40)  NULL,
    order_delivered_customer_date VARCHAR(40)  NULL,
    order_estimated_delivery_date VARCHAR(40)  NULL
);

BULK INSERT #stg_orders
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_orders_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

INSERT INTO dbo.orders (
    order_id, customer_id, order_status, order_purchase_timestamp,
    order_approved_at, order_delivered_carrier_date,
    order_delivered_customer_date, order_estimated_delivery_date
)
SELECT
    LTRIM(RTRIM(order_id)),
    LTRIM(RTRIM(customer_id)),
    LTRIM(RTRIM(order_status)),
    CAST(order_purchase_timestamp AS DATETIME2(3)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(order_approved_at)), '') AS DATETIME2(3)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(order_delivered_carrier_date)), '') AS DATETIME2(3)),
    TRY_CAST(NULLIF(LTRIM(RTRIM(order_delivered_customer_date)), '') AS DATETIME2(3)),
    CAST(order_estimated_delivery_date AS DATETIME2(3))
FROM #stg_orders;
DROP TABLE #stg_orders;
GO

-- ============================================================================
-- 7) dbo.order_items (112,650 rows · LF 0x0a · #stg_order_items + loaded_at)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_order_items') IS NOT NULL DROP TABLE #stg_order_items;
CREATE TABLE #stg_order_items (
    order_id            VARCHAR(32)    NULL,
    order_item_id       INT            NULL,
    product_id          VARCHAR(32)    NULL,
    seller_id           VARCHAR(32)    NULL,
    shipping_limit_date DATETIME2(3)   NULL,
    price               DECIMAL(12, 2) NULL,
    freight_value       DECIMAL(12, 2) NULL
);

BULK INSERT #stg_order_items
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_order_items_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

INSERT INTO dbo.order_items (
    order_id, order_item_id, product_id, seller_id,
    shipping_limit_date, price, freight_value
)
SELECT
    LTRIM(RTRIM(order_id)),
    order_item_id,
    LTRIM(RTRIM(product_id)),
    LTRIM(RTRIM(seller_id)),
    shipping_limit_date,
    price,
    freight_value
FROM #stg_order_items;
DROP TABLE #stg_order_items;
GO

-- ============================================================================
-- 8) dbo.order_payments (103,886 rows · LF 0x0a · #stg_order_payments + loaded_at)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_order_payments') IS NOT NULL DROP TABLE #stg_order_payments;
CREATE TABLE #stg_order_payments (
    order_id             VARCHAR(100)   NULL,
    payment_sequential   INT            NULL,
    payment_type         VARCHAR(30)    NULL,
    payment_installments INT            NULL,
    payment_value        DECIMAL(12, 2) NULL
);

BULK INSERT #stg_order_payments
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_order_payments_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

INSERT INTO dbo.order_payments (
    order_id, payment_sequential, payment_type, payment_installments, payment_value
)
SELECT
    LTRIM(RTRIM(order_id)),
    payment_sequential,
    LTRIM(RTRIM(payment_type)),
    payment_installments,
    payment_value
FROM #stg_order_payments;
DROP TABLE #stg_order_payments;
GO

-- ============================================================================
-- 9) dbo.order_reviews (99,224 rows · CRLF \r\n · Direct BULK INSERT)
-- ============================================================================
BULK INSERT dbo.order_reviews
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist-Store\olist_order_reviews_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '\r\n',
    CODEPAGE = '65001',
    TABLOCK
);
GO

-- ============================================================================
-- 10) dbo.marketing_qualified_leads (8,000 rows · LF 0x0a · #stg_mql + loaded_at)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_mql') IS NOT NULL DROP TABLE #stg_mql;
CREATE TABLE #stg_mql (
    mql_id             CHAR(32)    NULL,
    first_contact_date DATE        NULL,
    landing_page_id    CHAR(32)    NULL,
    origin             VARCHAR(30) NULL
);

BULK INSERT #stg_mql
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist_Marketing_funnel\olist_marketing_qualified_leads_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

DELETE FROM dbo.closed_deals;
DELETE FROM dbo.marketing_qualified_leads;

INSERT INTO dbo.marketing_qualified_leads (
    mql_id, first_contact_date, landing_page_id, origin
)
SELECT
    LTRIM(RTRIM(mql_id)),
    first_contact_date,
    LTRIM(RTRIM(landing_page_id)),
    NULLIF(LTRIM(RTRIM(origin)), '')
FROM #stg_mql;
DROP TABLE #stg_mql;
GO

-- ============================================================================
-- 11) dbo.closed_deals (842 rows · LF 0x0a · #stg_closed_deals coercion)
-- ============================================================================
IF OBJECT_ID('tempdb..#stg_closed_deals') IS NOT NULL DROP TABLE #stg_closed_deals;
CREATE TABLE #stg_closed_deals (
    mql_id                        VARCHAR(32) NULL,
    seller_id                     VARCHAR(32) NULL,
    sdr_id                        VARCHAR(32) NULL,
    sr_id                         VARCHAR(32) NULL,
    won_date                      VARCHAR(30) NULL,
    business_segment              VARCHAR(50) NULL,
    lead_type                     VARCHAR(30) NULL,
    lead_behaviour_profile        VARCHAR(30) NULL,
    has_company                   VARCHAR(10) NULL,
    has_gtin                      VARCHAR(10) NULL,
    average_stock                 VARCHAR(20) NULL,
    business_type                 VARCHAR(30) NULL,
    declared_product_catalog_size VARCHAR(20) NULL,
    declared_monthly_revenue      VARCHAR(30) NULL
);

BULK INSERT #stg_closed_deals
FROM 'D:\Retail-Lakehouse-Platform\datasets\Olist_Marketing_funnel\olist_closed_deals_dataset.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    FIELDQUOTE = '"',
    ROWTERMINATOR = '0x0a',
    CODEPAGE = '65001',
    TABLOCK
);

INSERT INTO dbo.closed_deals (
    mql_id, seller_id, sdr_id, sr_id, won_date,
    business_segment, lead_type, lead_behaviour_profile,
    has_company, has_gtin, average_stock, business_type,
    declared_product_catalog_size, declared_monthly_revenue
)
SELECT
    LTRIM(RTRIM(mql_id)),
    LTRIM(RTRIM(seller_id)),
    LTRIM(RTRIM(sdr_id)),
    LTRIM(RTRIM(sr_id)),
    CAST(won_date AS DATETIME2(0)),
    NULLIF(LTRIM(RTRIM(business_segment)), ''),
    NULLIF(LTRIM(RTRIM(lead_type)), ''),
    NULLIF(LTRIM(RTRIM(lead_behaviour_profile)), ''),
    CASE
        WHEN LOWER(LTRIM(RTRIM(has_company))) = 'true'  THEN CAST(1 AS BIT)
        WHEN LOWER(LTRIM(RTRIM(has_company))) = 'false' THEN CAST(0 AS BIT)
        ELSE NULL
    END,
    CASE
        WHEN LOWER(LTRIM(RTRIM(has_gtin))) = 'true'  THEN CAST(1 AS BIT)
        WHEN LOWER(LTRIM(RTRIM(has_gtin))) = 'false' THEN CAST(0 AS BIT)
        ELSE NULL
    END,
    NULLIF(LTRIM(RTRIM(average_stock)), ''),
    NULLIF(LTRIM(RTRIM(business_type)), ''),
    CAST(TRY_CAST(NULLIF(LTRIM(RTRIM(declared_product_catalog_size)), '') AS DECIMAL(10, 1)) AS INT),
    CAST(declared_monthly_revenue AS DECIMAL(14, 2))
FROM #stg_closed_deals;
DROP TABLE #stg_closed_deals;
GO

-- ============================================================================
-- 12) Full Row Count Parity Verification
-- ============================================================================
SELECT 'dbo.dim_geolocation'                   AS table_name, COUNT(*) AS actual_rows, 1000163 AS expected_historical_rows FROM dbo.dim_geolocation
UNION ALL SELECT 'dbo.product_category_name_translation', COUNT(*),      71 FROM dbo.product_category_name_translation
UNION ALL SELECT 'dbo.products',                          COUNT(*),   32951 FROM dbo.products
UNION ALL SELECT 'dbo.sellers',                           COUNT(*),    3095 FROM dbo.sellers
UNION ALL SELECT 'dbo.customers',                         COUNT(*),   99441 FROM dbo.customers
UNION ALL SELECT 'dbo.orders',                            COUNT(*),   99441 FROM dbo.orders
UNION ALL SELECT 'dbo.order_items',                       COUNT(*),  112650 FROM dbo.order_items
UNION ALL SELECT 'dbo.order_payments',                    COUNT(*),  103886 FROM dbo.order_payments
UNION ALL SELECT 'dbo.order_reviews',                     COUNT(*),   99224 FROM dbo.order_reviews
UNION ALL SELECT 'dbo.marketing_qualified_leads',         COUNT(*),    8000 FROM dbo.marketing_qualified_leads
UNION ALL SELECT 'dbo.closed_deals',                      COUNT(*),     842 FROM dbo.closed_deals;
GO
