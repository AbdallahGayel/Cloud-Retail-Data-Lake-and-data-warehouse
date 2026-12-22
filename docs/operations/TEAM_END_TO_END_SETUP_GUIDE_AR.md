# الدليل التعليمي والتشغيلي الشامل — بناء وربط منصة Retail Lakehouse من الصفر حتى Fabric

> **الغرض من هذا الدليل:** مرجع تعليمي متكامل للفريق يشرح **كل خطوة تمت في المشروع من البداية** مع السكربتات الكاملة والأوامر العملية والقرارات الهندسية، بحيث يتمكّن أي عضو في الفريق من فهم البنية وإعادة بناء البيئة كاملة من الصفر أو شرحها في المناقشات التقنية.
>
> **ملاحظة أمنية:** لا يحتوي هذا الملف ولا أي سكربت في المستودع على كلمات مرور أو مفاتيح حقيقية — استبدل القيم بين الأقواس `<...>` محليًا أو في ملف `.env` غير المتتبع في Git.

---

## 0. خريطة التنفيذ الكاملة من الصفر (End-to-End Architecture)

```mermaid
flowchart TB
    subgraph L1["1. المصادر المحلية (Local Sources)"]
        CSV1["Olist + Funnel CSVs<br/>(11 ملف · 1.66M صف)"]
        SQL["Microsoft SQL Server<br/>Cloud_Retail_Data_Lakehouse_v2<br/>(12 جدول + Watermark SP)"]
        MDB["MongoDB 8.3.11 (TLS preferTLS)<br/>retail_reviews.order_reviews<br/>(99,224 وثيقة BSON)"]
        CSV1 -->|"00 DDL + 02 BULK INSERT"| SQL
        CSV1 -->|"01 DDL + mongodb_reviews_loader.py"| MDB
    end

    subgraph L2["2. التخزين السحابي (Azure ADLS Gen2)"]
        ADLS["Storage Account: stolistlakehouse01<br/>Container: retail-lakehouse<br/>Hierarchical Namespace = Enabled<br/>6 مجالات داخل bronze/"]
    end

    subgraph L3["3. الجسر والربط (Gateway & Fabric Connections)"]
        GW["On-Premises Data Gateway<br/>Retail-Lakehouse-Gateway-01"]
        CONN_SQL["Connection: SQL-Retail-Source-01<br/>(Gateway + Basic Auth)"]
        CONN_MDB["Connection: MongoDB_Local_Retail_Reviews<br/>(Gateway + TLS + SCRAM-SHA-256)"]
        CONN_ADLS["Connection: ADLS-Retail-Lakehouse-Gateway<br/>(Cloud OAuth + Allow Gateway Usage)"]
        SQL --> GW --> CONN_SQL
        MDB --> GW --> CONN_MDB
        ADLS --- CONN_ADLS
    end

    subgraph L4["4. Microsoft Fabric Lakehouse"]
        PL["Data Pipeline<br/>PL_SQLServer_To_ADLS_Bronze_Metadata_Load"]
        SC["OneLake Shortcuts (Zero-Copy)<br/>Files/bronze/* -> ADLS Gen2"]
        LH["Retail_Analytics_Lakehouse<br/>Silver -> Gold -> Gov -> Ops -> Power BI"]
        CONN_SQL --> PL
        CONN_MDB --> PL
        PL -->|"Parquet + JSON"| CONN_ADLS --> ADLS
        ADLS -.->|"Zero-Copy Link"| SC --> LH
    end
```

### ترتيب الخطوات الـ 4 الأساسية
1. **SQL Server:** إنشاء القاعدة الـ 12 جدولًا + التحميل الشامل `BULK INSERT` + تهيئة الـ Watermark ومستخدم `retail_fabric_ro`.
2. **MongoDB 8.3:** إنشاء الـ Collection بـ `$jsonSchema` Validator + تحميل الـ `99,224` وثيقة BSON عبر Python + إنشاء مستخدم `fabric_reader` + تفعيل شهادة TLS للـ Gateway.
3. **Azure Storage (ADLS Gen2):** إنشاء حساب التخزين بالـ Hierarchical Namespace + مجلدات Bronze الـ 6 + صلاحيات Azure RBAC.
4. **Microsoft Fabric:** إنشاء الـ Workspace والـ Lakehouse + ربط ADLS عبر OneLake Shortcuts + تنصيب On-Premises Gateway + إنشاء الـ 3 اتصالات + تشغيل البايب لاين.

---

## 1. المرحلة الأولى — Microsoft SQL Server (`Cloud_Retail_Data_Lakehouse_v2`)

### 1.1 السكربتات الجاهزة في المستودع
| الترتيب | الملف | الوظيفة |
|---|---|---|
| **1** | [`sql/ingestion/00_create_all_sqlserver_tables_ddl.sql`](../../sql/ingestion/00_create_all_sqlserver_tables_ddl.sql) | إنشاء قاعدة البيانات والـ **12 جدولًا** والفهارس والـ Foreign Keys والـ Stored Procedure ونموذج مستخدم القراءة `retail_fabric_ro` |
| **2** | [`sql/ingestion/02_bulk_insert_all_olist_tables.sql`](../../sql/ingestion/02_bulk_insert_all_olist_tables.sql) | تحميل كل الـ **11 ملف CSV** بالترتيب الصحيح للاعتماديات (`1,659,764` صفًا تاريخيًا) مع فحص التطابق في النهاية |
| **3** | [`sql/ingestion/etl_bronze_watermark.sql`](../../sql/ingestion/etl_bronze_watermark.sql) | تعبئة جدول `dbo.etl_bronze_watermark` (`TaskOrder 1..10`) ومنح `EXECUTE` على `usp_update_bronze_watermark` |
| **مرجع** | [`sql/ingestion/01_create_and_load_marketing_funnel.sql`](../../sql/ingestion/01_create_and_load_marketing_funnel.sql) | نسخة مستقلة لتحميل جدولي Marketing Funnel فقط (`MQL` + `closed_deals`) |

---

### 1.2 الجداول الـ 12 والقرارات الهندسية في تصميمها

| # | الجدول | المفتاح الأساسي (PK) | عدد الصفوف التاريخي | قرار هندسي مهم للفريق |
|---|---|---|---:|---|
| 1 | `dbo.dim_geolocation` | بدون PK (مكرر بالمصدر) | `1,000,163` | يحتوي على إحداثيات مكررة وخارج البرازيل؛ تُنظف لاحقًا في Silver إلى `19,015` ZIP فريد |
| 2 | `dbo.product_category_name_translation` | `product_category_name` | `71` | ترجمة أسماء الفئات من البرتغالية للإنجليزية |
| 3 | `dbo.products` | `product_id` | `32,951` | نُحتفظ بأسماء الأعمدة الأصلية (`product_name_lenght`) في المصدر؛ `FK_products_category` بـ **`WITH NOCHECK`** لوجود فئتين (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`) غير موجودتين في جدول الترجمة |
| 4 | `dbo.sellers` | `seller_id` | `3,095` | البائعون النشطون الذين باعوا طلبات فعلية في المتجر |
| 5 | `dbo.customers` | `customer_id` | `99,441` | يضم عمود `loaded_at DATETIME2(3) DEFAULT SYSUTCDATETIME()` للتحميل التزايدي |
| 6 | `dbo.orders` | `order_id` | `99,441` | `FK_orders_customers` بـ `WITH NOCHECK` + فهرس على `order_purchase_timestamp` + `loaded_at` |
| 7 | `dbo.order_items` | `(order_id, order_item_id)` | `112,650` | مفتاح مركب؛ **ممنوع** تجميع `product_id` لأن العميل يشتري أكثر من وحدة كسطور متتالية + `loaded_at` |
| 8 | `dbo.order_payments` | `(order_id, payment_sequential)` | `103,886` | يدعم الدفع المقسّم (حتى `29` دفعة لطلب واحد) + `loaded_at` |
| 9 | `dbo.order_reviews` | `(review_id, order_id)` | `99,224` | نسخة علائقية احتياطية؛ المسار الفعلي للبايب لاين يقرأ التقييمات من **MongoDB** |
| 10 | `dbo.marketing_qualified_leads` | `mql_id` | `8,000` | بداية قمع التسويق B2B + `loaded_at` |
| 11 | `dbo.closed_deals` | `mql_id` (`UNIQUE seller_id`) | `842` | **عمدًا بدون FK إلى `dbo.sellers`** لأن `462` من أصل `842` بائعًا متعاقدًا لم ينفذوا أول طلب بيع بعد؛ عمود `average_stock` نوعه `VARCHAR(20)` لأنه فئات نصية مثل `'20-50'` |
| 12 | `dbo.etl_bronze_watermark` | `(SchemaName, TableName)` | `10` | جدول التحكم في البايب لاين (`INCREMENTAL` vs `FULL`, `LastWatermarkValue`, `IsActive`) |

---

### 1.3 تفاصيل ومطبات `BULK INSERT` في SQL Server
عند تحميل ملفات CSV بـ `BULK INSERT` واجهنا 3 مطبات حقيقية تم حلها داخل [`02_bulk_insert_all_olist_tables.sql`](../../sql/ingestion/02_bulk_insert_all_olist_tables.sql):
1. **اختلاف نهايات السطور (`LF` مقابل `CRLF`):**
   - **9 ملفات** تستخدم Unix LF فقط ← يجب استخدام `ROWTERMINATOR = '0x0a'`.
   - **ملفان فقط** (`product_category_name_translation.csv` و `olist_order_reviews_dataset.csv`) يستخدمان Windows CRLF ← يجب استخدام `ROWTERMINATOR = '\r\n'`.
2. **القيم النصية المقتبسة (`"cat, wolf"`):** استخدام `FORMAT = 'CSV', FIELDQUOTE = '"', CODEPAGE = '65001'` يحمي الفواصل داخل النصوص والرموز البرتغالية (UTF-8).
3. **جداول التحضير المؤقتة (`#stg_*`):**
   - الجداول التي فيها `'True'/'False'` (تتحول إلى `BIT`) أو `'2000.0'` (تتحول إلى `INT`) أو خلايا أرقام/تواريخ فارغة، أو التي أضفنا لها عمود `loaded_at DEFAULT SYSUTCDATETIME()` لا يصلح معها `BULK INSERT` المباشر — لذلك نحمّل الملف أولًا في `#stg_*` مؤقت ثم نُجري `INSERT INTO ... SELECT` مع `TRY_CAST` و `NULLIF` ثم نحذف `#stg_*`.

---

### 1.4 تهيئة Watermark ومستخدم Fabric الأقل امتيازًا (`retail_fabric_ro`)
1. نفّذ [`00_create_all_sqlserver_tables_ddl.sql`](../../sql/ingestion/00_create_all_sqlserver_tables_ddl.sql) في SSMS (بعد استبدال `<REPLACE_WITH_STRONG_PASSWORD>` وفك التعليق عن القسم `6`).
2. نفّذ [`02_bulk_insert_all_olist_tables.sql`](../../sql/ingestion/02_bulk_insert_all_olist_tables.sql) (تأكد من مسار مجلد `datasets/`).
3. نفّذ [`etl_bronze_watermark.sql`](../../sql/ingestion/etl_bronze_watermark.sql) لإنشاء `usp_update_bronze_watermark` ومنح `retail_fabric_ro` الصلاحيات التالية فقط:
   - `db_datareader` لقراءة الجداول.
   - `GRANT EXECUTE ON OBJECT::dbo.usp_update_bronze_watermark TO [retail_fabric_ro]` لتحديث الـ Watermark بعد نجاح النسخ إلى Bronze.

**تأكد من إعدادات الشبكة لـ SQL Server (عشان الـ Gateway يشوفه):**
- افتح **SQL Server Configuration Manager** ← **SQL Server Network Configuration** ← فعّل **TCP/IP** ← اجعل البورت **`1433`** نشطًا لـ `127.0.0.1` ← أعد تشغيل خدمة `SQL Server`.

---

## 2. المرحلة الثانية — MongoDB 8.3 (DDL + التحميل + المستخدم + TLS)

*(المرجع التفصيلي الإضافي: [`docs/operations/MONGODB_SETUP_RUNBOOK.md`](MONGODB_SETUP_RUNBOOK.md))*

### 2.1 لماذا MongoDB لتقييمات العملاء؟
محاكاة لمصدر شبه مهيكل (Semi-Structured Document Store): نحوّل كل صف تقييم من `olist_order_reviews_dataset.csv` إلى وثيقة BSON متداخلة (`Nested Document`) تحتوي 3 كائنات فرعية:
- `comment`: `{ title, message }`
- `timestamps`: `{ review_creation_date_raw, review_answer_timestamp_raw, source_timezone_note }`
- `source_lineage`: `{ source_system, source_file, source_file_sha256, source_row_number, ingestion_run_id, ingested_at_utc, schema_version }`
- ومفتاح فريد حتمي **`_id = "{review_id}::{order_id}"`** لمنع التكرار عند إعادة التشغيل (`Idempotent InsertOne`) ولحل مشكلة وجود نفس `review_id` على أكثر من طلب.

---

### 2.2 الخطوة 1 — إنشاء Collection والـ `$jsonSchema` Validator والـ Indexes (DDL)
السكربت: [`scripts/mongodb/01_create_order_reviews_collection.mongosh.js`](../../scripts/mongodb/01_create_order_reviews_collection.mongosh.js)

يقوم بـ:
- إنشاء `retail_reviews.order_reviews` (أو تحديثه بـ `collMod` لو موجود) مع قواعد تحقق صارمة: `validationLevel: "strict"`, `validationAction: "error"`.
- إنشاء 3 فهارس: `_id_` (تلقائي)، `review_id_1`، و `order_id_1`.

**التشغيل (PowerShell — أو انسخ محتوى الملف في MongoDB Compass ← `_MONGOSH`):**
```powershell
mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\01_create_order_reviews_collection.mongosh.js
```

---

### 2.3 الخطوة 2 — تحويل CSV إلى BSON وتحميل البيانات (`99,224` وثيقة)
السكربت: [`src/ingestion/mongodb_reviews_loader.py`](../../src/ingestion/mongodb_reviews_loader.py)

1. **اختبار جاف بدون كتابة (`Dry Run`):**
```powershell
python .\src\ingestion\mongodb_reviews_loader.py `
  --csv-path .\datasets\Olist-Store\olist_order_reviews_dataset.csv `
  --dry-run
```
2. **التحميل الفعلي إلى MongoDB:**
```powershell
python .\src\ingestion\mongodb_reviews_loader.py `
  --csv-path .\datasets\Olist-Store\olist_order_reviews_dataset.csv `
  --mongo-uri "mongodb://127.0.0.1:27017" `
  --database retail_reviews `
  --collection order_reviews
```
- يكتب كل الوثائق المتطابقة مع الـ Validator، ويوجّه أي صف مرفوض إلى ملف Quarantine JSONL بدون إيقاف اللودر.

---

### 2.4 الخطوة 3 — إنشاء مستخدم القراءة `fabric_reader`
السكربت: [`scripts/mongodb/02_create_fabric_reader_user.mongosh.js`](../../scripts/mongodb/02_create_fabric_reader_user.mongosh.js)

**نقطتان حاسمتان اكتشفناهما عمليًا في موصل Fabric:**
1. أنشئ `fabric_reader` **في قاعدتي `admin` و `retail_reviews` معًا** بنفس كلمة المرور وبصلاحية `{ role: "read", db: "retail_reviews" }` مع `mechanisms: ["SCRAM-SHA-256", "SCRAM-SHA-1"]` لأن موصل Fabric قد يمرر `authSource` مختلفًا حسب نسخة التعريف.
2. استخدم **حروف وأرقام فقط** (مثل 16 حرفًا/رقمًا بدون `@` أو `$`) لأن الرموز الخاصة كسرت مصادقة SCRAM في الموصل القديم داخل الـ Gateway.

**التشغيل:**
```powershell
mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\02_create_fabric_reader_user.mongosh.js
```
*(سيطلب منك كلمة المرور بشكل تفاعلي عبر `passwordPrompt()` — لا تُخزن في الكود إطلاقًا).*

---

### 2.5 الخطوة 4 — تفعيل شهادة TLS للربط مع Fabric Gateway (`MongoDB 8.3`)
السكربت: [`scripts/setup_mongodb_tls.ps1`](../../scripts/setup_mongodb_tls.ps1) *(يُشغّل في PowerShell كـ Administrator)*.

**ماذا يفعل السكربت خطوة بخطوة؟**
1. يولّد شهادة X.509 ذاتية التوقيع (SAN لـ `DNS: localhost` و `IP: 127.0.0.1`) عبر OpenSSL ويدمج المفتاح في `mongodb.pem`.
2. يثبّت الشهادة `mongodb.crt` داخل مخزن الشهادات الموثوق لويندوز: `Cert:\LocalMachine\Root` (ضروري عشان الـ Gateway يثق في الشهادة).
3. يأخذ نسخة احتياطية `mongod.cfg.pre_tls.bak` ويضيف إعدادات `net.tls` داخل `C:\Program Files\MongoDB\Server\8.3\bin\mongod.cfg`.
4. يعيد تشغيل خدمة Windows Service المسماة `MongoDB`.

> ⚠️ **تنبيه مهم خاص بـ MongoDB 8.3 (عطل `SERVER-72839`):**
> في MongoDB `8.3` على ويندوز، تشغيل `mode: preferTLS` مع `certificateKeyFile` فقط قد يجعل الخدمة تفشل في البدء (`Error running WiredTiger` / TLS init) ما لم تضف سطرَي **`CAFile`** و **`allowConnectionsWithoutCertificates: true`** داخل `mongod.cfg`:
> ```yaml
> net:
>   port: 27017
>   bindIp: 127.0.0.1
>   tls:
>     mode: preferTLS
>     certificateKeyFile: C:\Program Files\MongoDB\Server\8.3\bin\mongodb.pem
>     CAFile: C:\Program Files\MongoDB\Server\8.3\bin\mongodb.crt
>     allowConnectionsWithoutCertificates: true
> ```

**فحص الحالة الحيّة بدون تعديل (Read-Only):**
```powershell
mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\00_export_live_ddl.mongosh.js
```

---

## 3. المرحلة الثالثة — إنشاء Azure Storage Account (`ADLS Gen2`)

### 3.1 خطوات الإنشاء عبر Azure Portal
1. افتح [Azure Portal](https://portal.azure.com) ← ابحث عن **Storage accounts** ← اضغط **+ Create**.
2. في تبويب **Basics**:
   - **Subscription / Resource Group:** اختر اشتراكك وأنشئ Resource Group (مثل `rg-retail-lakehouse-dev`).
   - **Storage account name:** اسم فريد عالميًا بحروف صغيرة وأرقام فقط (في مشروعنا: **`stolistlakehouse01`**).
   - **Region:** نفس منطقة Microsoft Fabric Workspace (أو الأقرب لك، مثل `South Africa North` أو `East US`).
   - **Performance / Redundancy:** `Standard` + `LRS` (أنسب لتكلفة POC).
3. في تبويب **Advanced** (**الخطوة الأهم!**):
   - فعّل علامة صح على **`Enable hierarchical namespace`** ← ده اللي بيحول Storage Account العادي إلى **Azure Data Lake Storage Gen2 (ADLS Gen2)** الحقيقي وبيفعل بروتوكول `dfs.core.windows.net` والمجلدات الذرية؛ **ولا يمكن تغييره بعد الإنشاء!**
4. اضغط **Review + create** ← **Create**.

### 3.2 إنشاء الـ Container (File System) ومجلدات Bronze الـ 6
بعد إنشاء الحساب:
1. افتح **`stolistlakehouse01`** ← من القائمة الجانبية افتح **Data storage** ← **Containers** ← اضغط **+ Container**.
2. أنشئ Container باسم **`retail-lakehouse`** (و `Private` access level).
3. داخل `retail-lakehouse` أنشئ هيكل المجلدات التالي (`bronze/` مقسّم حسب الـ 6 Business Domains):
   - `bronze/crm/customers/`
   - `bronze/sales/orders/` · `bronze/sales/order_items/` · `bronze/sales/order_payments/`
   - `bronze/catalog/products/` · `bronze/catalog/sellers/` · `bronze/catalog/product_category_name_translation/`
   - `bronze/reference/dim_geolocation/`
   - `bronze/marketing/marketing_qualified_leads/` · `bronze/marketing/closed_deals/`
   - `bronze/reviews/order_reviews/`

### 3.3 بديل سريع عبر Azure CLI (PowerShell)
```powershell
# 1) تسجيل الدخول وتحديد المتغيرات
az login
$RG = "rg-retail-lakehouse-dev"
$LOC = "southafricanorth"
$STG = "stolistlakehouse01"

# 2) إنشاء Storage Account مع تفعيل Hierarchical Namespace (ADLS Gen2)
az storage account create `
  --name $STG `
  --resource-group $RG `
  --location $LOC `
  --sku Standard_LRS `
  --kind StorageV2 `
  --enable-hierarchical-namespace true

# 3) إنشاء الحاوية والمجلدات الستة عبر AAD Auth
az storage fs create -n retail-lakehouse --account-name $STG --auth-mode login
foreach ($dir in @(
  "bronze/crm/customers",
  "bronze/sales/orders", "bronze/sales/order_items", "bronze/sales/order_payments",
  "bronze/catalog/products", "bronze/catalog/sellers", "bronze/catalog/product_category_name_translation",
  "bronze/reference/dim_geolocation",
  "bronze/marketing/marketing_qualified_leads", "bronze/marketing/closed_deals",
  "bronze/reviews/order_reviews"
)) {
  az storage fs directory create -n $dir -f retail-lakehouse --account-name $STG --auth-mode login
}
```

### 3.4 ضبط صلاحيات الوصول (Azure RBAC)
- من داخل Storage Account `stolistlakehouse01` ← **Access Control (IAM)** ← **+ Add role assignment**:
  - **Role:** `Storage Blob Data Contributor`
  - **Assign access to:** User / Service Principal المستخدم داخل Microsoft Fabric (نفس الحساب اللي هتعمل بيه `OAuth 2.0` في اتصال ADLS).

---

## 4. المرحلة الرابعة — التكامل داخل Microsoft Fabric (Storage + SQL Server + MongoDB)

### 4.1 إنشاء الـ Workspace والـ Schema-Enabled Lakehouse
1. افتح [app.fabric.microsoft.com](https://app.fabric.microsoft.com) ← **Workspaces** ← **+ New workspace** (اسم: `Retail Lakehouse Platform`، مع ربطه بسعة Fabric Trial أو Capacity).
2. داخل الـ Workspace اضغط **+ New item** ← اختر **Lakehouse**:
   - **Name:** `Retail_Analytics_Lakehouse`
   - ✅ فعّل خيار **`Lakehouse schemas (Public Preview)`** أثناء الإنشاء — ده مهم جدًا لأنه بيسمح لنا نفصل الطبقات كـ Schemas معزولة: `bronze_stream.*`, `silver.*`, `gold.*`, `gov.*`, `ops.*` بدل ما الدنيا تتلخبط جوه `dbo`.

---

### 4.2 ربط Azure Storage (ADLS Gen2) عبر OneLake Shortcuts (Zero-Copy)
ليه بنعمل **Shortcut** بدل ما ننسخ الملفات من ADLS جوه OneLake؟
عشان ADLS Gen2 يفضل هو **المصدر الفيزيائي الوحيد (Canonical Store)**، وفي نفس الوقت نوتبوكات Spark في Fabric تقرأ منه بمسارات نسبية نظيفة (`Files/bronze/...`) بدون تكرار تخزين (`Zero-Copy`):

1. افتح **`Retail_Analytics_Lakehouse`** ← اضغط على الـ 3 نقاط جنب مجلد **`Files`** ← **New shortcut**.
2. اختر **Azure Data Lake Storage Gen2**.
3. أدخل الرابط: `https://stolistlakehouse01.dfs.core.windows.net`
4. **Authentication:** اختار `Organizational account` وسجّل دخول (أو اختار الـ Cloud Connection الموجودة).
5. **Target path:** اختر `retail-lakehouse/bronze` واعمل اسم الـ Shortcut: **`bronze`** (أو أنشئها لكل مجال تحت `Files/bronze/`).
6. تأكد إن المسارات ظهرت في Lakehouse كالتالي: `Files/bronze/sales/orders/...` — وقتها أي نوتبوك يقرأ بـ `spark.read.parquet("Files/bronze/sales/orders/")`.

---

### 4.3 تنصيب وتسجيل On-Premises Data Gateway على Windows
عشان Fabric السحابي يقدر يكلم **SQL Server** و **MongoDB** اللي شغالين على جهازك المحلي بدون فتح بورتات خطرة على الإنترنت:
1. حمّل وثبّت تطبيق **On-premises data gateway** (Standard Mode، مش Personal Mode) من مايكروسوفت على نفس جهاز Windows اللي عليه SQL Server و MongoDB.
2. سجّل دخول بنفس حساب Fabric الخاص بك، وأنشئ Gateway Cluster باسم **`Retail-Lakehouse-Gateway-01`** مع Recovery Key تحفظه في مكان آمن.
3. تأكد من فتح علامة خضراء **`Online / Ready`** في **Fabric → Settings (⚙️) → Manage connections and gateways → On-premises data gateways**.

---

### 4.4 إنشاء الـ 3 اتصالات في Fabric (`Manage Connections and Gateways`)

من أيقونة الترس **⚙️ (Settings)** فوق يمين ← **Manage connections and gateways** ← تبويب **Connections** ← **+ New**:

#### الاتصال (1): Microsoft SQL Server المحلي
| الحقل | القيمة |
|---|---|
| **Connection mode** | `On-premises` |
| **Gateway cluster name** | `Retail-Lakehouse-Gateway-01` |
| **Connection name** | `SQL-Retail-Source-01` |
| **Connection type** | `SQL Server` |
| **Server** | `localhost,1433` *(أو اسم السيرفر المحلي مع البورت)* |
| **Database** | `Cloud_Retail_Data_Lakehouse_v2` |
| **Authentication method** | `Basic` (`Username: retail_fabric_ro` + كلمة المرور) |
| **Encrypted connection / Privacy** | `Not encrypted` أو `Encrypted` (حسب شهادة SQL المحلية) / `Organizational` |

#### الاتصال (2): MongoDB 8.3 المحلي (مع TLS)
| الحقل | القيمة |
|---|---|
| **Connection mode** | `On-premises` |
| **Gateway cluster name** | `Retail-Lakehouse-Gateway-01` |
| **Connection name** | `MongoDB_Local_Retail_Reviews` |
| **Connection type** | `MongoDB` *(Version 1.1)* |
| **Server** | `localhost:27017` *(أو `127.0.0.1:27017`)* |
| **Database** | `retail_reviews` |
| **Authentication method** | `Basic` (`Username: fabric_reader` + كلمة المرور الخالية من `@`/`$`) |
| **SSL / TLS** | ✅ **Enabled** (الشهادة مثبّتة في `Cert:\LocalMachine\Root`) |
| **Privacy level** | `Organizational` |

#### الاتصال (3): Azure ADLS Gen2 (الوجهة السحابية للبايب لاين)
| الحقل | القيمة |
|---|---|
| **Connection mode** | `Cloud` |
| **Connection name** | `ADLS-Retail-Lakehouse-Gateway` |
| **Connection type** | `Azure Data Lake Storage Gen2` |
| **URL** | `https://stolistlakehouse01.dfs.core.windows.net/retail-lakehouse` |
| **Authentication method** | `OAuth 2.0` (سجّل دخول بالحساب اللي واخد `Storage Blob Data Contributor`) |
| **Privacy level** | `Organizational` |
| **إعداد إجباري حاسم** ⚠️ | ✅ فعّل **`Allow this connection to be utilized with either on-premises data gateways or VNet data gateways`** |

> ⚠️ **لماذا هذا الخيار إجباري في اتصال ADLS؟**
> لأن مصدر البيانات (`SQL Server` أو `MongoDB`) يمر عبر **On-Premises Data Gateway**، بينما الوجهة (`ADLS Gen2`) في السحابة. بدون تفعيل هذا المربع في اتصال ADLS، سيرفض Fabric حفظ أو تشغيل الـ Copy Activity ويطلع خطأ Gateway Compatibility.

---

### 4.5 ربط وتشغيل الـ Data Pipeline الموحد
1. استخدم القالب المعقّم في المستودع: [`pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json`](../../pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json) (راجع [`pipelines/README.md`](../../pipelines/README.md)).
2. عند استيراده في Fabric Data Pipeline (`PL_SQLServer_To_ADLS_Bronze_Metadata_Load`)، استبدل الـ 3 Placeholders بـ GUIDs الاتصالات اللي أنشأتها:
   - `Lookup_Bronze_Table_List` ← يستخدم **`SQL-Retail-Source-01`**
   - `FE_Load_Bronze_Tables -> Copy_Current_Table_To_Bronze` ← مصدر **`SQL-Retail-Source-01`** ← وجهة **`ADLS-Retail-Lakehouse-Gateway`** (يكتب Parquet مضغوط بـ Snappy/VertiParquet).
   - `Copy_MongoDB_Reviews_To_Bronze` ← مصدر **`MongoDB_Local_Retail_Reviews`** ← وجهة **`ADLS-Retail-Lakehouse-Gateway`** (يكتب JSON بصيغة `setOfObjects`).
   - بعد نجاح النقل ← يشغّل `Run_Silver_Orchestrator` (`NB_Orchestrate_Silver`) ← ثم `Run_Gold_Orchestrator` (`NB_Orchestrate_Gold`).

---

## 5. مرجع الأخطاء الحقيقية التي حللناها في المشروع (دروس مستفادة للفريق)

| المشكلة التي واجهتنا | السبب الجذري | الحل الموثق |
|---|---|---|
| فشل `BULK INSERT` في Marketing Funnel ومعظم ملفات Olist | نهايات السطور كانت `LF` (`\n`) وليست `CRLF`، ووجود قيم مثل `'True'` و `'2000.0'` | استخدام `ROWTERMINATOR = '0x0a'` (ما عدا `translation` و `order_reviews` فهما `'\r\n'`) + جداول `#stg_*` |
| فشل `FK_products_category` عند التحميل | فئتان (`pc_gamer`, `portateis_cozinha_...`) في `products` غير موجودتين في جدول الترجمة | إنشاء القيد بـ `WITH NOCHECK` ومعالجة الترجمة في `silver.products` / `gold.dim_product` |
| فشل ربط `closed_deals.seller_id` بـ `dbo.sellers` | `462` بائعًا متعاقدًا لم ينفذوا أي طلب بيع في المتجر بعد | إلغاء الـ FK في المصدر ومعالجته بعلم `is_active_seller_in_store` في Silver |
| فشل تشغيل خدمة MongoDB 8.3 بعد تفعيل TLS (`SERVER-72839`) | تفعيل `preferTLS` بـ `certificateKeyFile` فقط يسبب تعطل بدء التشغيل في 8.3 على ويندوز | إضافة `CAFile` و `allowConnectionsWithoutCertificates: true` في `mongod.cfg` وتثبيت `.crt` في `Cert:\LocalMachine\Root` |
| فشل مصادقة `SCRAM-SHA-256` من موصل Fabric MongoDB | استخدام رموز `@` و `$` في كلمة المرور، أو اختلاف `authSource` بين `admin` و `retail_reviews` | إنشاء `fabric_reader` في **القاعدتين** بنفس كلمة المرور (حروف وأرقام فقط ≥ 12) |
| رفض Fabric تشغيل Copy من SQL/MongoDB إلى ADLS Gen2 | الوجهة سحابية والمصدر يمر عبر On-Premises Gateway | تفعيل `"Allow this connection to be utilized with either on-premises data gateways or VNet data gateways"` في اتصال ADLS |
| فشل `NB_Silver_Order_Items` مع طلبات الـ Simulator الجديدة | وجود `assert` ثابت على إجمالي البيانات التاريخية (`== 13591643.70`) + `WRITE_ENABLED = False` | الترقية إلى `Delta MERGE INTO` على `(order_id, order_item_id)` وفحص `>=` خط الأساس + تطابق `price + freight = total` |
