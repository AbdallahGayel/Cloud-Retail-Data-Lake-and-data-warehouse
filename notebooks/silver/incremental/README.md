# Incremental Folder-Read Silver Notebooks (`notebooks/silver/incremental/`)

This directory contains **Incremental-Watermark-ready** copies of all 11 Bronze-to-Silver PySpark notebooks, keeping the original single-snapshot baseline notebooks in [`notebooks/silver/`](../) untouched.

## Reading Strategy by Bronze Load Mode

| Mode | Notebooks (11 Total) | Bronze Read Pattern | Why |
|---|---|---|---|
| **Incremental Folder Read + True `Delta MERGE INTO` (`7`)** | `NB_Silver_Orders`, `NB_Silver_Order_Items`, `NB_Silver_Order_Payments`, `NB_Silver_Customers`, `NB_Silver_Marketing_Qualified_Leads`, `NB_Silver_Closed_Deals`, `NB_Silver_Order_Reviews_MongoDB` | Reads Bronze folder across Parquet/JSON files, deduplicates by PK (`loaded_at` + `_source_file` desc), and executes **null-safe `<=>` `Delta MERGE INTO`** (`_target_exists` check + bootstrap fallback). | Combines historical baseline files + new incremental watermark files without rewriting immutable history or creating duplicate PKs. |
| **Dynamic Latest Full Snapshot (`4`)** | `NB_Silver_Products`, `NB_Silver_Product_Category_Translation`, `NB_Silver_Sellers`, `NB_Silver_Dim_Geolocation` | Dynamically selects the newest `.parquet` file via `notebookutils.fs.ls(...)` instead of hardcoding a filename. | `FULL` tables write a complete copy per pipeline run; reading the whole folder would duplicate unchanged rows across snapshots. |

## Safety Lock & Orchestration Concurrency
- All **7 `Delta MERGE INTO` incremental notebooks** default to `WRITE_ENABLED = True` for idempotent incremental execution; the **4 Dynamic Full Snapshot notebooks** retain `WRITE_ENABLED = False` standalone unless invoked with `WRITE_ENABLED = True` by `NB_Orchestrate_Silver`.
- `NB_Orchestrate_Silver.ipynb` runs with `CONCURRENCY = 2` to prevent Fabric Trial `HTTP 430` CU throttling during parallel DAG execution.
