# MongoDB Setup Runbook — `retail_reviews.order_reviews`

> **Scope:** Everything done in local MongoDB for the Retail Lakehouse POC: CSV → BSON transformation, collection DDL (validator + indexes), insertion, users/credentials, TLS, and the Microsoft Fabric connection.
> **Live state checked:** 2026-12-10, read-only (`listCollections`, `listIndexes`, `usersInfo`, `getCmdLineOpts`) against `mongodb://127.0.0.1:27017`.
> **Shell:** All local commands are Windows PowerShell unless labelled `mongosh`.

---

## 0. Live State Snapshot (2026-12-10)

| Item | Value |
|---|---|
| Server | MongoDB `8.3.11`, Windows service `MongoDB` |
| Bind / port | `127.0.0.1:27017` |
| TLS | `net.tls.mode: preferTLS` (self-signed cert, see §5) |
| **Authorization** | **`disabled`** ⚠️ (see §8) |
| Database / collection | `retail_reviews.order_reviews` |
| Documents | `99,224` |
| Validator | `$jsonSchema`, `validationLevel: strict`, `validationAction: error` |
| Indexes | `_id_`, `review_id_1`, `order_id_1` |
| Users | `fabric_reader@admin` and `fabric_reader@retail_reviews` — role `read` on `retail_reviews`, `SCRAM-SHA-1` + `SCRAM-SHA-256` |
| `mongo_admin` | **Not present** (was proposed, never created) |

---

## 1. Files

| File | Purpose |
|---|---|
| [`scripts/mongodb/00_export_live_ddl.mongosh.js`](../../scripts/mongodb/00_export_live_ddl.mongosh.js) | **Read-only** export of validator, indexes, count, users (no passwords) |
| [`scripts/mongodb/01_create_order_reviews_collection.mongosh.js`](../../scripts/mongodb/01_create_order_reviews_collection.mongosh.js) | **DDL**: create collection + validator + indexes (idempotent; `collMod` if it exists) |
| [`scripts/mongodb/02_create_fabric_reader_user.mongosh.js`](../../scripts/mongodb/02_create_fabric_reader_user.mongosh.js) | Create/update read-only `fabric_reader` (password via `passwordPrompt()`) |
| [`src/ingestion/mongodb_reviews_loader.py`](../../src/ingestion/mongodb_reviews_loader.py) | CSV → nested BSON transform + idempotent bulk **insert** |
| [`tests/test_mongodb_reviews_loader.py`](../../tests/test_mongodb_reviews_loader.py) | Loader unit tests |
| [`scripts/setup_mongodb_tls.ps1`](../../scripts/setup_mongodb_tls.ps1) | Self-signed TLS for the Fabric On-Premises Data Gateway |
| [`pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json`](../../pipelines/PL_SQLServer_To_ADLS_Bronze_Metadata_Load.template.json) | `Copy_MongoDB_Reviews_To_Bronze` activity (MongoDB → ADLS Bronze JSON) |
| [`pipelines/README.md`](../../pipelines/README.md) | Gateway / TLS / SCRAM connection requirements |
| [`.env.example`](../../.env.example) | Variable names only (`MONGODB_URI`, `MONGODB_DATABASE`, …) |

---

## 2. End-to-End Order of Execution

```mermaid
flowchart LR
    A["CSV<br/>olist_order_reviews_dataset.csv"] --> B["01 DDL<br/>collection + validator + indexes"]
    B --> C["Loader<br/>mongodb_reviews_loader.py"]
    C --> D["retail_reviews.order_reviews<br/>99,224 docs"]
    D --> E["02 fabric_reader user"]
    E --> F["TLS preferTLS<br/>setup_mongodb_tls.ps1"]
    F --> G["Fabric Gateway connection"]
    G --> H["Copy_MongoDB_Reviews_To_Bronze<br/>ADLS bronze/reviews/order_reviews"]
    H --> I["NB_Silver_Order_Reviews_MongoDB<br/>silver.order_reviews"]
```

---

## 3. Collection Creation (DDL)

The validator below is the **exact** live definition exported on 2026-12-10. It was originally created manually in Compass (the agent was explicitly forbidden from creating collections/validators at the time), and is now captured in [`01_create_order_reviews_collection.mongosh.js`](../../scripts/mongodb/01_create_order_reviews_collection.mongosh.js).

```powershell
mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\01_create_order_reviews_collection.mongosh.js
```
*(`mongosh` was not on PATH earlier — alternatively paste the file into **MongoDB Compass → `_MONGOSH`**.)*

**Core of the script (`mongosh`):**
```javascript
db.getSiblingDB("retail_reviews").createCollection("order_reviews", {
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["_id","review_id","order_id","review_score","comment","timestamps","source_lineage"],
    properties: {
      _id:          { bsonType: "string" },
      review_id:    { bsonType: "string" },
      order_id:     { bsonType: "string" },
      review_score: { bsonType: "int", minimum: 1, maximum: 5 },
      comment: { bsonType: "object", required: ["title","message"], properties: {
        title:   { bsonType: ["string","null"] },
        message: { bsonType: ["string","null"] } } },
      timestamps: { bsonType: "object",
        required: ["review_creation_date_raw","review_answer_timestamp_raw","source_timezone_note"],
        properties: {
          review_creation_date_raw:    { bsonType: "string" },
          review_answer_timestamp_raw: { bsonType: "string" },
          source_timezone_note:        { bsonType: "string" } } },
      source_lineage: { bsonType: "object",
        required: ["source_system","source_file","source_file_sha256","source_row_number",
                   "ingestion_run_id","ingested_at_utc","schema_version"],
        properties: {
          source_system:      { bsonType: "string" },
          source_file:        { bsonType: "string" },
          source_file_sha256: { bsonType: "string" },
          source_row_number:  { bsonType: "int" },
          ingestion_run_id:   { bsonType: "string" },
          ingested_at_utc:    { bsonType: "date" },
          schema_version:     { bsonType: "string" } } }
    } } },
  validationLevel: "strict",
  validationAction: "error"
});

db.getSiblingDB("retail_reviews").order_reviews.createIndex({ review_id: 1 }, { name: "review_id_1" });
db.getSiblingDB("retail_reviews").order_reviews.createIndex({ order_id: 1 },  { name: "order_id_1" });
```

**Design notes**
- Uniqueness is enforced by the composite `_id = "{review_id}::{order_id}"` (Olist has `review_id` values that repeat across orders), so `review_id_1` / `order_id_1` are **non-unique** lookup indexes.
- Timestamps are kept as raw source strings (`*_raw`) + `source_timezone_note` because the Olist CSV has naive timestamps with no timezone; typing happens in Silver.

---

## 4. CSV → BSON Transformation and Insert

### 4.1 Transformation ([`build_review_document`](../../src/ingestion/mongodb_reviews_loader.py#L96-L157))
| Check / mapping | Rule |
|---|---|
| CSV header | Must equal exactly: `review_id, order_id, review_score, review_comment_title, review_comment_message, review_creation_date, review_answer_timestamp` |
| Encoding | `utf-8-sig`, `newline=""` (RFC-4180 multi-line comments preserved) |
| `review_id`, `order_id` | 32-char hex, else `INVALID_REVIEW_ID` / `INVALID_ORDER_ID` |
| `review_score` | `int` 1–5, else `INVALID_REVIEW_SCORE_TYPE` / `_RANGE` |
| Timestamps | `YYYY-MM-DD HH:MM:SS`, else `INVALID_TIMESTAMP:<field>` |
| Empty title/message | → BSON `null` (text otherwise kept verbatim) |
| Duplicate `_id` inside CSV | Rejected `DUPLICATE_COMPOSITE_KEY_IN_CSV` |
| Extra CSV columns | Rejected `EXTRA_CSV_COLUMNS` |

**Resulting document shape:**
```json
{
  "_id": "<review_id>::<order_id>",
  "review_id": "<hex32>",
  "order_id": "<hex32>",
  "review_score": 5,
  "comment": { "title": null, "message": "..." },
  "timestamps": {
    "review_creation_date_raw": "2018-01-18 00:00:00",
    "review_answer_timestamp_raw": "2018-01-18 21:46:59",
    "source_timezone_note": "unspecified_naive_source_string"
  },
  "source_lineage": {
    "source_system": "olist_csv",
    "source_file": "olist_order_reviews_dataset.csv",
    "source_file_sha256": "<sha256>",
    "source_row_number": 1,
    "ingestion_run_id": "<uuid4>",
    "ingested_at_utc": { "$date": "..." },
    "schema_version": "1.0.0"
  }
}
```

### 4.2 Insert ([`_flush_batch`](../../src/ingestion/mongodb_reviews_loader.py#L165-L287))
- `bulk_write([InsertOne(doc), ...], ordered=False)` in batches (default `1000`).
- **Never overwrites:** on duplicate key (`11000`) it reads the existing doc and compares stable fields (`review_id, order_id, review_score, comment, timestamps`) → `matched` if identical, else quarantined `DUPLICATE_KEY_CONTENT_MISMATCH`. Reruns are safe.
- Rejected/failed records → `logs/reviews_quarantine.jsonl`.
- Exit codes: `0` clean, `2` rejected/failed present, `1` fatal error.
- Credentials in the printed summary are masked by `redact_mongo_uri`.

### 4.3 Run commands
```powershell
# Unit tests
python -m unittest tests.test_mongodb_reviews_loader -v

# Dry run (no MongoDB connection)
python -m src.ingestion.mongodb_reviews_loader --csv-path .\datasets\Olist-Store\olist_order_reviews_dataset.csv --dry-run

# Live insert — set the URI only in your session/.env (never commit it)
$env:MONGODB_URI = "mongodb://127.0.0.1:27017"
python -m src.ingestion.mongodb_reviews_loader --csv-path .\datasets\Olist-Store\olist_order_reviews_dataset.csv --database retail_reviews --collection order_reviews --batch-size 1000
```
> [!NOTE]
> The exact command used for the original live load is not recorded in the repository or conversation (it was run manually). The outcome is recorded: `99,224` documents (see [`evidence_log.md`](../../local_workspace/audits_and_inventories/evidence_log.md)).

### 4.4 Verify (`mongosh`)
```javascript
use retail_reviews
db.order_reviews.estimatedDocumentCount()                 // 99224
db.order_reviews.countDocuments({ "comment.title": null })   // 87656 at assessment time
db.order_reviews.countDocuments({ "comment.message": null }) // 58247 at assessment time
db.order_reviews.findOne()
```

---

## 5. TLS for the Fabric Gateway

Run once in **PowerShell as Administrator**:
```powershell
.\scripts\setup_mongodb_tls.ps1
# or with explicit paths
.\scripts\setup_mongodb_tls.ps1 -MongoBinDir "C:\Program Files\MongoDB\Server\8.3\bin" -OpenSslPath "C:\Program Files\Git\usr\bin\openssl.exe"
```
What it does:
1. Generates a self-signed cert (`CN=localhost`, SAN `localhost` + `127.0.0.1`, 825 days) with OpenSSL → `mongodb.key/.crt/.pem` in the MongoDB `bin` folder.
2. Imports the cert into `Cert:\LocalMachine\Root`.
3. Backs up `mongod.cfg` to `mongod.cfg.pre_tls.bak` and adds `net.tls.mode: preferTLS` + `certificateKeyFile`.
4. Restarts the `MongoDB` service.

---

## 6. Users and Authentication

### 6.1 Read-only Fabric user
```powershell
mongosh "mongodb://127.0.0.1:27017" --file .\scripts\mongodb\02_create_fabric_reader_user.mongosh.js
```
Equivalent manual commands (`mongosh`):
```javascript
use admin
db.createUser({ user: "fabric_reader", pwd: passwordPrompt(), roles: [{ role: "read", db: "retail_reviews" }] })
use retail_reviews
db.createUser({ user: "fabric_reader", pwd: passwordPrompt(), roles: [{ role: "read", db: "retail_reviews" }] })
```
- The user exists in **both** `admin` and `retail_reviews` because the Fabric connector's `authSource` was uncertain during troubleshooting. Keep both passwords identical.
- **Password rule: letters and digits only.** A password containing `@` and `$` caused `Unable to authenticate using sasl protocol mechanism SCRAM-SHA-256 ... Authentication failed`; it was fixed with `updateUser(..., { pwd: "<alphanumeric>" })`.

### 6.2 Enabling / disabling authorization (Admin PowerShell)
```powershell
# Enable
$cfg = "C:\Program Files\MongoDB\Server\8.3\bin\mongod.cfg"
Copy-Item $cfg "$cfg.bak" -Force
(Get-Content $cfg -Raw) -replace 'authorization:\s*disabled', 'authorization: enabled' | Set-Content $cfg -Encoding ascii
Restart-Service MongoDB; Get-Service MongoDB
```
If `mongod.cfg` has no `security:` block yet, add:
```yaml
security:
  authorization: enabled
```
> [!IMPORTANT]
> Create an admin login **before** enabling authorization, otherwise you lock yourself out of Compass:
> `db.getSiblingDB("admin").createUser({ user: "mongo_admin", pwd: passwordPrompt(), roles: ["root"] })`

---

## 7. Microsoft Fabric Connection

| Setting | Value |
|---|---|
| Gateway | On-Premises Data Gateway registered in workspace `dev_env` (machine must be on) |
| Connection type | MongoDB (via gateway) |
| Server | **`127.0.0.1:27017`** (use the IP, not `localhost`) |
| Authentication | Basic — `fabric_reader` / alphanumeric password |
| TLS | Server `preferTLS`; cert trusted in `LocalMachine\Root` |
| Database / Collection | `retail_reviews` / `order_reviews` |
| Pipeline placeholder | `<FABRIC_MONGODB_CONNECTION_ID>` in the pipeline template |
| ADLS destination connection | Enable **"Allow this connection to be utilized with either on-premises data gateways or VNet data gateways"** |

**Copy activity `Copy_MongoDB_Reviews_To_Bronze`:**
- Source: `MongoDbV2Source`, `batchSize: 10000`.
- Sink: ADLS Gen2 file system `retail-lakehouse`, directory `bronze/reviews/order_reviews`, format **JSON**, file pattern **`Set of objects`** (`setOfObjects`).
- File name (dynamic content):
  ```text
  @concat('order_reviews_', formatDateTime(utcNow(), 'yyyyMMdd_HHmmss'), '_', pipeline().RunId, '.jsonl')
  ```
- Runs after `FE_Load_Bronze_Tables` succeeds.

Downstream: [`NB_Silver_Order_Reviews_MongoDB.ipynb`](../../notebooks/silver/NB_Silver_Order_Reviews_MongoDB.ipynb) (and the [incremental version](../../notebooks/silver/incremental/NB_Silver_Order_Reviews_MongoDB.ipynb)) → `silver.order_reviews`.

---

## 8. Known Gaps and Risks (found 2026-12-10)

> [!WARNING]
> **Authorization is currently `disabled`.** Anyone on the machine can read/write MongoDB without credentials (it is bound to `127.0.0.1` only, which limits exposure). Create `mongo_admin` first, then re-enable `authorization: enabled` (§6.2) and re-test the Fabric connection.

> [!NOTE]
> **Resolved — Simulator review `source_lineage` compliance:** `build_mongo_review_doc()` in [`retail_event_producer.py`](../../src/simulator/retail_event_producer.py#L675-L733) now populates all required `source_lineage` fields (`source_system`, `source_file`, `source_file_sha256`, `source_row_number`, `ingestion_run_id`, `sim_tag`, `ingested_at_utc`, `schema_version`) plus `timestamps.loaded_at`, satisfying the `strict` / `error` `$jsonSchema` validator (verified by `test_mongo_review_lineage_matches_json_schema` and `test_build_mongo_review_doc_schema_and_late_score_correlation` in [`tests/test_retail_event_producer.py`](../../tests/test_retail_event_producer.py)).

> [!NOTE]
> **Incremental watermark field.** The incremental guides use `timestamps.loaded_at` as the MongoDB watermark. The simulator adds this field, but the original 99,224 CSV-loaded documents do not have it (the loader uses `source_lineage.ingested_at_utc`). Confirm the watermark expression handles missing `loaded_at`.

---

## 9. Cleanup of Simulated Reviews (`mongosh`)
```javascript
db.getSiblingDB("retail_reviews").order_reviews.deleteMany({ order_id: /^51a00000/ })
```
