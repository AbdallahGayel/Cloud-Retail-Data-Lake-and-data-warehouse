USE Cloud_Retail_Data_Lakehouse_v2;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @BaselineWatermark DATETIME2(3) = DATEADD(SECOND, 1, SYSUTCDATETIME());

    MERGE dbo.etl_bronze_watermark AS tgt
    USING (VALUES
        -- 6 جداول INCREMENTAL
        (1,  'dbo', 'customers',                         'crm/customers',                            'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),
        (2,  'dbo', 'orders',                            'sales/orders',                             'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),
        (3,  'dbo', 'order_items',                       'sales/order_items',                        'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),
        (4,  'dbo', 'order_payments',                    'sales/order_payments',                     'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),
        (9,  'dbo', 'marketing_qualified_leads',         'marketing/marketing_qualified_leads',      'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),
        (10, 'dbo', 'closed_deals',                      'marketing/closed_deals',                   'INCREMENTAL', 'loaded_at', @BaselineWatermark, 1),

        -- 3 جداول FULL نشطة
        (5,  'dbo', 'products',                          'catalog/products',                         'FULL',        NULL,        NULL,               1),
        (6,  'dbo', 'sellers',                           'catalog/sellers',                          'FULL',        NULL,        NULL,               1),
        (7,  'dbo', 'product_category_name_translation', 'catalog/product_category_name_translation', 'FULL',       NULL,        NULL,               1),

        -- جدول مرجعي ثابت (غير نشط يومياً لتوفير الموارد)
        (8,  'dbo', 'dim_geolocation',                   'reference/dim_geolocation',                'FULL',        NULL,        NULL,               0)
    ) AS src (TaskOrder, SchemaName, TableName, FolderPath, LoadMode, WatermarkColumn, LastWatermarkValue, IsActive)
    ON tgt.SchemaName = src.SchemaName AND tgt.TableName = src.TableName
    WHEN MATCHED THEN
        UPDATE SET
            tgt.TaskOrder          = src.TaskOrder,
            tgt.FolderPath         = src.FolderPath,
            tgt.LoadMode           = src.LoadMode,
            tgt.WatermarkColumn    = src.WatermarkColumn,
            tgt.LastWatermarkValue = COALESCE(tgt.LastWatermarkValue, src.LastWatermarkValue),
            tgt.IsActive           = src.IsActive
    WHEN NOT MATCHED THEN
        INSERT (TaskOrder, SchemaName, TableName, FolderPath, LoadMode, WatermarkColumn, LastWatermarkValue, IsActive)
        VALUES (src.TaskOrder, src.SchemaName, src.TableName, src.FolderPath, src.LoadMode, src.WatermarkColumn, src.LastWatermarkValue, src.IsActive);

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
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

-- Post-check
SELECT TaskOrder, TableName, LoadMode, WatermarkColumn, LastWatermarkValue, LastRunAt, IsActive
FROM dbo.etl_bronze_watermark
ORDER BY TaskOrder;


USE Cloud_Retail_Data_Lakehouse_v2;
GO
SELECT name, type_desc
FROM sys.database_principals
WHERE type IN ('S', 'U', 'G')
  AND name NOT IN ('dbo', 'guest', 'INFORMATION_SCHEMA', 'sys');


  USE Cloud_Retail_Data_Lakehouse_v2;
GO
GRANT EXECUTE ON OBJECT::dbo.usp_update_bronze_watermark TO [retail_fabric_ro];
GO