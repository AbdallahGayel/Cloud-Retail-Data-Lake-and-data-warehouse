/* ============================================================================
   00_create_all_sqlserver_tables_ddl.sql
   Complete SQL Server DDL for Cloud_Retail_Data_Lakehouse_v2 (12 Tables + SP)

   Extracted & verified against live SQL Server schema on 2026-12-11:
     - 8 Olist Store tables (dbo.dim_geolocation, dbo.product_category_name_translation,
       dbo.products, dbo.sellers, dbo.customers, dbo.orders, dbo.order_items,
       dbo.order_payments)
     - 1 Relational backup reviews table (dbo.order_reviews; live pipeline reads
       order_reviews from MongoDB retail_reviews.order_reviews)
     - 2 Marketing Funnel tables (dbo.marketing_qualified_leads, dbo.closed_deals)
     - 1 Metadata Watermark table + Stored Procedure (dbo.etl_bronze_watermark,
       dbo.usp_update_bronze_watermark)
     - Least-privilege Fabric reader login/user template (retail_fabric_ro)
   ============================================================================ */

-- ----------------------------------------------------------------------------
-- 0) Create Database (if not exists) & Switch Context
-- ----------------------------------------------------------------------------
IF DB_ID(N'Cloud_Retail_Data_Lakehouse_v2') IS NULL
BEGIN
    CREATE DATABASE [Cloud_Retail_Data_Lakehouse_v2];
END;
GO

USE [Cloud_Retail_Data_Lakehouse_v2];
GO

-- ----------------------------------------------------------------------------
-- 1) Drop existing tables in FK-safe dependency order (for clean re-runs)
-- ----------------------------------------------------------------------------
IF OBJECT_ID('dbo.closed_deals', 'U')                      IS NOT NULL DROP TABLE dbo.closed_deals;
IF OBJECT_ID('dbo.marketing_qualified_leads', 'U')         IS NOT NULL DROP TABLE dbo.marketing_qualified_leads;
IF OBJECT_ID('dbo.order_reviews', 'U')                     IS NOT NULL DROP TABLE dbo.order_reviews;
IF OBJECT_ID('dbo.order_payments', 'U')                    IS NOT NULL DROP TABLE dbo.order_payments;
IF OBJECT_ID('dbo.order_items', 'U')                       IS NOT NULL DROP TABLE dbo.order_items;
IF OBJECT_ID('dbo.orders', 'U')                            IS NOT NULL DROP TABLE dbo.orders;
IF OBJECT_ID('dbo.customers', 'U')                         IS NOT NULL DROP TABLE dbo.customers;
IF OBJECT_ID('dbo.sellers', 'U')                           IS NOT NULL DROP TABLE dbo.sellers;
IF OBJECT_ID('dbo.products', 'U')                          IS NOT NULL DROP TABLE dbo.products;
IF OBJECT_ID('dbo.product_category_name_translation', 'U') IS NOT NULL DROP TABLE dbo.product_category_name_translation;
IF OBJECT_ID('dbo.dim_geolocation', 'U')                   IS NOT NULL DROP TABLE dbo.dim_geolocation;
IF OBJECT_ID('dbo.etl_bronze_watermark', 'U')              IS NOT NULL DROP TABLE dbo.etl_bronze_watermark;
GO

-- ----------------------------------------------------------------------------
-- 2) Reference & Catalog Tables
-- ----------------------------------------------------------------------------
CREATE TABLE dbo.dim_geolocation (
    geolocation_zip_code_prefix CHAR(5)       NOT NULL,
    geolocation_lat             FLOAT         NOT NULL,
    geolocation_lng             FLOAT         NOT NULL,
    geolocation_city            NVARCHAR(100) NOT NULL,
    geolocation_state           CHAR(2)       NOT NULL
);
GO

CREATE TABLE dbo.product_category_name_translation (
    product_category_name         VARCHAR(100) NOT NULL,
    product_category_name_english VARCHAR(100) NULL,
    CONSTRAINT PK_product_category_name_translation PRIMARY KEY (product_category_name)
);
GO

CREATE TABLE dbo.products (
    product_id                 VARCHAR(100)   NOT NULL,
    product_category_name      VARCHAR(100)   NULL,
    product_name_lenght        INT            NULL, -- Preserves original Olist CSV spelling
    product_description_lenght INT            NULL, -- Preserves original Olist CSV spelling
    product_photos_qty         INT            NULL,
    product_weight_g           DECIMAL(12, 2) NULL,
    product_length_cm          DECIMAL(12, 2) NULL,
    product_height_cm          DECIMAL(12, 2) NULL,
    product_width_cm           DECIMAL(12, 2) NULL,
    CONSTRAINT PK_products PRIMARY KEY (product_id)
);
GO

-- Two categories exist in olist_products_dataset.csv ('pc_gamer',
-- 'portateis_cozinha_e_preparadores_de_alimentos') that are absent from
-- product_category_name_translation.csv, so FK_products_category is WITH NOCHECK.
ALTER TABLE dbo.products WITH NOCHECK
    ADD CONSTRAINT FK_products_category FOREIGN KEY (product_category_name)
        REFERENCES dbo.product_category_name_translation (product_category_name);
GO

CREATE NONCLUSTERED INDEX IX_products_category
    ON dbo.products (product_category_name);
GO

CREATE TABLE dbo.sellers (
    seller_id              VARCHAR(50)   NOT NULL,
    seller_zip_code_prefix VARCHAR(5)    NULL,
    seller_city            NVARCHAR(100) NULL,
    seller_state           CHAR(2)       NULL,
    CONSTRAINT PK_sellers PRIMARY KEY (seller_id)
);
GO

CREATE NONCLUSTERED INDEX IX_sellers_zip_code
    ON dbo.sellers (seller_zip_code_prefix);
GO

-- ----------------------------------------------------------------------------
-- 3) Customer, Orders & Transactional Tables (with Incremental loaded_at)
-- ----------------------------------------------------------------------------
CREATE TABLE dbo.customers (
    customer_id              VARCHAR(100)  NOT NULL,
    customer_unique_id       VARCHAR(100)  NOT NULL,
    customer_zip_code_prefix VARCHAR(5)    NULL,
    customer_city            NVARCHAR(100) NULL,
    customer_state           CHAR(2)       NULL,
    loaded_at                DATETIME2(3)  NOT NULL
        CONSTRAINT DF_customers_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_customers PRIMARY KEY (customer_id)
);
GO

CREATE NONCLUSTERED INDEX IX_customers_customer_unique_id
    ON dbo.customers (customer_unique_id);
GO

CREATE NONCLUSTERED INDEX IX_customers_zip_code
    ON dbo.customers (customer_zip_code_prefix);
GO

CREATE TABLE dbo.orders (
    order_id                      VARCHAR(100) NOT NULL,
    customer_id                   VARCHAR(100) NOT NULL,
    order_status                  VARCHAR(30)  NOT NULL,
    order_purchase_timestamp      DATETIME2(3) NOT NULL,
    order_approved_at             DATETIME2(3) NULL,
    order_delivered_carrier_date  DATETIME2(3) NULL,
    order_delivered_customer_date DATETIME2(3) NULL,
    order_estimated_delivery_date DATETIME2(3) NOT NULL,
    loaded_at                     DATETIME2(3) NOT NULL
        CONSTRAINT DF_orders_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_orders PRIMARY KEY (order_id)
);
GO

ALTER TABLE dbo.orders WITH NOCHECK
    ADD CONSTRAINT FK_orders_customers FOREIGN KEY (customer_id)
        REFERENCES dbo.customers (customer_id);
GO

CREATE NONCLUSTERED INDEX IX_orders_customer_id
    ON dbo.orders (customer_id);
GO

CREATE NONCLUSTERED INDEX IX_orders_purchase_timestamp
    ON dbo.orders (order_purchase_timestamp);
GO

CREATE TABLE dbo.order_items (
    order_id            VARCHAR(32)    NOT NULL,
    order_item_id       INT            NOT NULL,
    product_id          VARCHAR(32)    NOT NULL,
    seller_id           VARCHAR(32)    NOT NULL,
    shipping_limit_date DATETIME2(3)   NOT NULL,
    price               DECIMAL(12, 2) NOT NULL,
    freight_value       DECIMAL(12, 2) NOT NULL,
    loaded_at           DATETIME2(3)   NOT NULL
        CONSTRAINT DF_order_items_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_order_items PRIMARY KEY (order_id, order_item_id)
);
GO

CREATE NONCLUSTERED INDEX IX_order_items_product_id
    ON dbo.order_items (product_id);
GO

CREATE NONCLUSTERED INDEX IX_order_items_seller_id
    ON dbo.order_items (seller_id);
GO

CREATE TABLE dbo.order_payments (
    order_id             VARCHAR(100)   NOT NULL,
    payment_sequential   INT            NOT NULL,
    payment_type         VARCHAR(30)    NOT NULL,
    payment_installments INT            NOT NULL,
    payment_value        DECIMAL(12, 2) NOT NULL,
    loaded_at            DATETIME2(3)   NOT NULL
        CONSTRAINT DF_order_payments_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_order_payments PRIMARY KEY (order_id, payment_sequential),
    CONSTRAINT FK_order_payments_orders FOREIGN KEY (order_id)
        REFERENCES dbo.orders (order_id)
);
GO

CREATE NONCLUSTERED INDEX IX_order_payments_order_id
    ON dbo.order_payments (order_id);
GO

-- Relational backup table; active lakehouse pipeline ingests reviews from MongoDB
CREATE TABLE dbo.order_reviews (
    review_id               VARCHAR(32)   NOT NULL,
    order_id                VARCHAR(100)  NOT NULL,
    review_score            TINYINT       NOT NULL,
    review_comment_title    NVARCHAR(MAX) NULL,
    review_comment_message  NVARCHAR(MAX) NULL,
    review_creation_date    DATETIME2(3)  NOT NULL,
    review_answer_timestamp DATETIME2(3)  NOT NULL,
    CONSTRAINT PK_order_reviews PRIMARY KEY (review_id, order_id),
    CONSTRAINT FK_order_reviews_orders FOREIGN KEY (order_id)
        REFERENCES dbo.orders (order_id)
);
GO

-- ----------------------------------------------------------------------------
-- 4) B2B Marketing Funnel Tables
--    NOTE: Do NOT enforce a FK from closed_deals.seller_id to dbo.sellers
--    because 462 of 842 won sellers have zero store orders in dbo.sellers.
-- ----------------------------------------------------------------------------
CREATE TABLE dbo.marketing_qualified_leads (
    mql_id             CHAR(32)     NOT NULL,
    first_contact_date DATE         NOT NULL,
    landing_page_id    CHAR(32)     NOT NULL,
    origin             VARCHAR(30)  NULL,
    loaded_at          DATETIME2(3) NOT NULL
        CONSTRAINT DF_mql_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_marketing_qualified_leads PRIMARY KEY (mql_id)
);
GO

CREATE TABLE dbo.closed_deals (
    mql_id                        CHAR(32)       NOT NULL,
    seller_id                     CHAR(32)       NOT NULL,
    sdr_id                        CHAR(32)       NOT NULL,
    sr_id                         CHAR(32)       NOT NULL,
    won_date                      DATETIME2(0)   NOT NULL,
    business_segment              VARCHAR(50)    NULL,
    lead_type                     VARCHAR(30)    NULL,
    lead_behaviour_profile        VARCHAR(30)    NULL,
    has_company                   BIT            NULL,
    has_gtin                      BIT            NULL,
    average_stock                 VARCHAR(20)    NULL, -- Range buckets: '1-5', '5-20', '20-50', '50-200', '200+', 'unknown'
    business_type                 VARCHAR(30)    NULL,
    declared_product_catalog_size INT            NULL,
    declared_monthly_revenue      DECIMAL(14, 2) NOT NULL,
    loaded_at                     DATETIME2(3)   NOT NULL
        CONSTRAINT DF_closed_deals_loaded_at DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_closed_deals PRIMARY KEY (mql_id),
    CONSTRAINT UQ_closed_deals_seller UNIQUE (seller_id),
    CONSTRAINT FK_closed_deals_mql FOREIGN KEY (mql_id)
        REFERENCES dbo.marketing_qualified_leads (mql_id)
);
GO

-- ----------------------------------------------------------------------------
-- 5) Metadata-Driven Watermark Control Table & Stored Procedure
-- ----------------------------------------------------------------------------
CREATE TABLE dbo.etl_bronze_watermark (
    TaskOrder          INT          NOT NULL,
    SchemaName         SYSNAME      NOT NULL CONSTRAINT DF_etl_bw_schema DEFAULT ('dbo'),
    TableName          SYSNAME      NOT NULL,
    FolderPath         VARCHAR(200) NOT NULL,
    LoadMode           VARCHAR(20)  NOT NULL,
    WatermarkColumn    SYSNAME      NULL,
    LastWatermarkValue DATETIME2(3) NULL,
    LastRunAt          DATETIME2(3) NULL,
    IsActive           BIT          NOT NULL CONSTRAINT DF_etl_bw_active DEFAULT ((1)),
    CONSTRAINT PK_etl_bronze_watermark PRIMARY KEY (SchemaName, TableName)
);
GO

CREATE OR ALTER PROCEDURE dbo.usp_update_bronze_watermark
    @SchemaName        SYSNAME,
    @TableName         SYSNAME,
    @NewWatermarkValue DATETIME2(3)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.etl_bronze_watermark
    SET LastWatermarkValue = CASE
                                 WHEN LoadMode = 'INCREMENTAL' THEN @NewWatermarkValue
                                 ELSE LastWatermarkValue
                             END,
        LastRunAt          = SYSUTCDATETIME()
    WHERE SchemaName = @SchemaName
      AND TableName  = @TableName;
END;
GO

-- ----------------------------------------------------------------------------
-- 6) Least-Privilege Fabric Gateway Reader Account Template
--    Uncomment and replace <REPLACE_WITH_STRONG_PASSWORD> before executing.
-- ----------------------------------------------------------------------------
/*
USE [master];
GO
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = N'retail_fabric_ro')
BEGIN
    CREATE LOGIN [retail_fabric_ro]
        WITH PASSWORD = N'<REPLACE_WITH_STRONG_PASSWORD>',
             CHECK_POLICY = ON,
             DEFAULT_DATABASE = [Cloud_Retail_Data_Lakehouse_v2];
END;
GO

USE [Cloud_Retail_Data_Lakehouse_v2];
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'retail_fabric_ro')
BEGIN
    CREATE USER [retail_fabric_ro] FOR LOGIN [retail_fabric_ro];
END;
GO

ALTER ROLE [db_datareader] ADD MEMBER [retail_fabric_ro];
GRANT EXECUTE ON OBJECT::dbo.usp_update_bronze_watermark TO [retail_fabric_ro];
GO
*/
