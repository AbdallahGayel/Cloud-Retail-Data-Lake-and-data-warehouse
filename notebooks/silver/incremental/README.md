# Incremental Folder-Read Silver Notebooks (`notebooks/silver/incremental/`)

This directory contains **Incremental-Watermark-ready** copies of all 11 Bronze-to-Silver PySpark notebooks, keeping the original single-snapshot baseline notebooks in [`notebooks/silver/`](../) untouched.

## Reading Strategy by Bronze Load Mode

| Mode | Notebooks (11 Total) | Bronze Read Pattern | Why |
|---|---|---|---|
| **Incremental Folder Read + PK Latest Dedup (`7`)** | `NB_Silver_Orders`, `NB_Silver_Order_Items`, `NB_Silver_Order_Payments`, `NB_Silver_Customers`, `NB_Silver_Marketing_Qualified_Leads`, `NB_Silver_Closed_Deals`, `NB_Silver_Order_Reviews_MongoDB` | Reads the **entire Bronze folder** (`Files/bronze/.../`) across all Parquet/JSON files, then deduplicates by Primary Key ordered by `loaded_at` (when present) + `_source_file` descending. | Combines historical baseline files + new incremental watermark files while preventing duplicate PKs if a source row is updated. |
| **Dynamic Latest Full Snapshot (`4`)** | `NB_Silver_Products`, `NB_Silver_Product_Category_Translation`, `NB_Silver_Sellers`, `NB_Silver_Dim_Geolocation` | Dynamically selects the newest `.parquet` file via `notebookutils.fs.ls(...)` instead of hardcoding a filename. | `FULL` tables write a complete copy per pipeline run; reading the whole folder would duplicate unchanged rows across snapshots. |

## Safety Lock
All 11 notebooks retain `WRITE_ENABLED = False` by default. Run a Dry Run in Fabric first, then flip `WRITE_ENABLED = True` (or pass `WRITE_ENABLED = True` from a Pipeline `Notebook Activity` parameter) to persist `silver.*` Delta tables.
