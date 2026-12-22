"""
Dashboard-as-Code generator for the Retail Lakehouse Platform
Data Engineering Monitoring & Multi-Domain Governance Power BI Project (.pbip).

Generates:
  - Retail_DE_Monitoring_Governance.pbip
  - Retail_DE_Monitoring_Governance.SemanticModel/ (TMDL model, 10 ops/gov tables,
    acyclic relationships, Power Query M parameters, and 38 DAX measures in _Metrics)
  - Retail_DE_Monitoring_Governance.Report/ (PBIR-Legacy report.json with 4 non-overlapping
    1280x720 pages + custom executive theme JSON)

Zero third-party dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path
from typing import Any


PROJECT_NAME = "Retail_DE_Monitoring_Governance"
DEFAULT_SERVER = "<YOUR_FABRIC_SQL_ENDPOINT>.datawarehouse.fabric.microsoft.com"
DEFAULT_DATABASE = "Retail_Analytics_Lakehouse"
PAGE_WIDTH = 1600
PAGE_HEIGHT = 900


def det_guid(seed: str) -> str:
    """Return a deterministic UUID string so repeated builds produce minimal diffs."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"retail-lakehouse-pbip::{seed}"))


def det_hex(seed: str, length: int = 20) -> str:
    """Return a deterministic hex identifier for PBIR visual/page names."""
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"retail-lakehouse-pbir::{seed}").hex[:length]


# ==============================================================================
# 1. SOURCE LAKEHOUSE TABLE SCHEMAS (100% Parity with ops.* & gov.* Notebooks)
# ==============================================================================
SOURCE_TABLES: list[dict[str, Any]] = [
    {
        "model_name": "ops_fact_pipeline_run_audit",
        "schema": "ops",
        "item": "fact_pipeline_run_audit",
        "description": "Audit log per collector/pipeline run with financial parity, SCD2 integrity, and platform health score.",
        "columns": [
            ("snapshot_id", "string", "none"),
            ("snapshot_date_key", "int64", "none"),
            ("pipeline_run_id", "string", "none"),
            ("collection_trigger", "string", "none"),
            ("run_started_at", "dateTime", "none"),
            ("run_finished_at", "dateTime", "none"),
            ("duration_seconds", "double", "sum"),
            ("total_tables", "int64", "sum"),
            ("total_views", "int64", "sum"),
            ("total_rows_all_tables", "int64", "sum"),
            ("total_size_mb", "double", "sum"),
            ("total_quarantine_rows", "int64", "sum"),
            ("error_object_count", "int64", "sum"),
            ("unreachable_bronze_folders", "int64", "sum"),
            ("financial_parity_passed", "boolean", "none"),
            ("scd2_integrity_passed", "boolean", "none"),
            ("silver_gmv", "double", "sum"),
            ("gold_orders_gmv", "double", "sum"),
            ("platform_health_score", "int64", "average"),
            ("status", "string", "none"),
            ("summary_notes", "string", "none"),
        ],
    },
    {
        "model_name": "ops_fact_table_inventory_snapshot",
        "schema": "ops",
        "item": "fact_table_inventory_snapshot",
        "description": "Time-series snapshot of table/view row counts, column counts, Delta file counts, storage MB, and freshness SLA.",
        "columns": [
            ("snapshot_id", "string", "none"),
            ("snapshot_ts", "dateTime", "none"),
            ("snapshot_date_key", "int64", "none"),
            ("pipeline_run_id", "string", "none"),
            ("schema_name", "string", "none"),
            ("object_name", "string", "none"),
            ("full_name", "string", "none"),
            ("object_type", "string", "none"),
            ("medallion_layer", "string", "none"),
            ("is_quarantine", "boolean", "none"),
            ("table_format", "string", "none"),
            ("row_count", "int64", "sum"),
            ("column_count", "int64", "sum"),
            ("num_files", "int64", "sum"),
            ("size_bytes", "int64", "sum"),
            ("size_mb", "double", "sum"),
            ("delta_version", "int64", "max"),
            ("last_commit_ts", "dateTime", "none"),
            ("hours_since_last_update", "double", "average"),
            ("freshness_sla_status", "string", "none"),
            ("collection_status", "string", "none"),
            ("error_message", "string", "none"),
        ],
    },
    {
        "model_name": "ops_fact_column_schema_snapshot",
        "schema": "ops",
        "item": "fact_column_schema_snapshot",
        "description": "Column-level schema snapshot tracking data types and nullability across snapshots for schema drift detection.",
        "columns": [
            ("snapshot_id", "string", "none"),
            ("snapshot_ts", "dateTime", "none"),
            ("schema_name", "string", "none"),
            ("object_name", "string", "none"),
            ("full_name", "string", "none"),
            ("object_type", "string", "none"),
            ("medallion_layer", "string", "none"),
            ("ordinal_position", "int64", "none"),
            ("column_name", "string", "none"),
            ("data_type", "string", "none"),
            ("is_nullable", "boolean", "none"),
            ("column_comment", "string", "none"),
        ],
    },
    {
        "model_name": "ops_fact_bronze_file_inventory",
        "schema": "ops",
        "item": "fact_bronze_file_inventory",
        "description": "File counts, sizes, and latest arrivals across the 11 ADLS Gen2 / OneLake shortcut Bronze folders.",
        "columns": [
            ("snapshot_id", "string", "none"),
            ("snapshot_ts", "dateTime", "none"),
            ("snapshot_date_key", "int64", "none"),
            ("bronze_domain", "string", "none"),
            ("entity_name", "string", "none"),
            ("folder_path", "string", "none"),
            ("file_format", "string", "none"),
            ("source_object", "string", "none"),
            ("file_count", "int64", "sum"),
            ("total_size_bytes", "int64", "sum"),
            ("total_size_mb", "double", "sum"),
            ("latest_file_name", "string", "none"),
            ("latest_file_modified_ts", "dateTime", "none"),
            ("folder_status", "string", "none"),
            ("error_message", "string", "none"),
        ],
    },
    {
        "model_name": "ops_fact_delta_operation_trace",
        "schema": "ops",
        "item": "fact_delta_operation_trace",
        "description": "Idempotent Delta transaction log extracted from DESCRIBE HISTORY (MERGE, WRITE, STREAMING commits).",
        "columns": [
            ("full_name", "string", "none"),
            ("delta_version", "int64", "none"),
            ("schema_name", "string", "none"),
            ("object_name", "string", "none"),
            ("medallion_layer", "string", "none"),
            ("commit_ts", "dateTime", "none"),
            ("operation", "string", "none"),
            ("user_name", "string", "none"),
            ("execution_source", "string", "none"),
            ("isolation_level", "string", "none"),
            ("is_blind_append", "boolean", "none"),
            ("rows_output", "int64", "sum"),
            ("rows_inserted", "int64", "sum"),
            ("rows_updated", "int64", "sum"),
            ("rows_deleted", "int64", "sum"),
            ("files_added", "int64", "sum"),
            ("files_removed", "int64", "sum"),
            ("bytes_written", "int64", "sum"),
            ("execution_time_ms", "int64", "sum"),
            ("operation_params_json", "string", "none"),
            ("last_collected_snapshot_id", "string", "none"),
        ],
    },
    {
        "model_name": "gov_dim_business_domain",
        "schema": "gov",
        "item": "dim_business_domain",
        "description": "5 governed business domains aligned directly with Microsoft Fabric OneLake Security read roles.",
        "columns": [
            ("domain_id", "string", "none"),
            ("domain_name", "string", "none"),
            ("domain_name_ar", "string", "none"),
            ("onelake_security_role", "string", "none"),
            ("data_owner", "string", "none"),
            ("data_steward", "string", "none"),
            ("endorsement_tier", "string", "none"),
            ("default_sensitivity", "string", "none"),
            ("domain_description", "string", "none"),
            ("core_assets", "string", "none"),
            ("updated_at", "dateTime", "none"),
        ],
    },
    {
        "model_name": "gov_dim_data_asset",
        "schema": "gov",
        "item": "dim_data_asset",
        "description": "Catalog of all Lakehouse tables and views mapped to domain, grain, PK, SCD type, and PII classification.",
        "columns": [
            ("asset_id", "string", "none"),
            ("schema_name", "string", "none"),
            ("object_name", "string", "none"),
            ("full_name", "string", "none"),
            ("object_type", "string", "none"),
            ("medallion_layer", "string", "none"),
            ("domain_id", "string", "none"),
            ("onelake_security_role", "string", "none"),
            ("endorsement_status", "string", "none"),
            ("grain_description", "string", "none"),
            ("primary_key_cols", "string", "none"),
            ("scd_type", "string", "none"),
            ("pii_classification", "string", "none"),
            ("source_system", "string", "none"),
            ("refresh_cadence", "string", "none"),
            ("business_description", "string", "none"),
            ("is_documented", "boolean", "none"),
            ("catalog_updated_at", "dateTime", "none"),
        ],
    },
    {
        "model_name": "gov_dim_business_glossary",
        "schema": "gov",
        "item": "dim_business_glossary",
        "description": "25 bilingual (EN/AR) approved retail KPIs and business glossary concepts across all domains.",
        "columns": [
            ("term_id", "string", "none"),
            ("term_name", "string", "none"),
            ("term_name_ar", "string", "none"),
            ("domain_id", "string", "none"),
            ("category", "string", "none"),
            ("business_definition", "string", "none"),
            ("business_definition_ar", "string", "none"),
            ("calculation_formula", "string", "none"),
            ("canonical_table", "string", "none"),
            ("canonical_column", "string", "none"),
            ("unit_of_measure", "string", "none"),
            ("approval_status", "string", "none"),
            ("sensitivity_label", "string", "none"),
            ("steward_domain", "string", "none"),
            ("glossary_updated_at", "dateTime", "none"),
        ],
    },
    {
        "model_name": "gov_bridge_glossary_column_lineage",
        "schema": "gov",
        "item": "bridge_glossary_column_lineage",
        "description": "Many-to-many lineage bridge connecting glossary terms to exact Gold and Silver columns.",
        "columns": [
            ("term_id", "string", "none"),
            ("schema_name", "string", "none"),
            ("table_name", "string", "none"),
            ("full_table_name", "string", "none"),
            ("column_name", "string", "none"),
            ("lineage_role", "string", "none"),
            ("notes", "string", "none"),
        ],
    },
    {
        "model_name": "gov_dim_column_catalog",
        "schema": "gov",
        "item": "dim_column_catalog",
        "description": "Automated column-level catalog flagging primary/surrogate keys, PII candidates, and glossary links.",
        "columns": [
            ("column_id", "string", "none"),
            ("schema_name", "string", "none"),
            ("object_name", "string", "none"),
            ("full_table_name", "string", "none"),
            ("object_type", "string", "none"),
            ("medallion_layer", "string", "none"),
            ("domain_id", "string", "none"),
            ("onelake_security_role", "string", "none"),
            ("ordinal_position", "int64", "none"),
            ("column_name", "string", "none"),
            ("data_type", "string", "none"),
            ("is_nullable", "boolean", "none"),
            ("is_key_column", "boolean", "none"),
            ("is_pii_candidate", "boolean", "none"),
            ("mapped_term_count", "int64", "sum"),
            ("column_description", "string", "none"),
            ("catalog_updated_at", "dateTime", "none"),
        ],
    },
    {
        "model_name": "gold_fact_live_orders",
        "schema": "gold",
        "item": "fact_live_orders",
        "description": "Real-time Eventstream live orders state materialized in Gold Delta for SQL Analytics Endpoint and Power BI.",
        "columns": [
            ("order_id", "string", "none"),
            ("sim_tag", "string", "none"),
            ("product_sk", "string", "none"),
            ("seller_sk", "string", "none"),
            ("event_date_key", "int64", "none"),
            ("current_event_status", "string", "none"),
            ("lifecycle_events_count", "int64", "sum"),
            ("first_event_utc", "dateTime", "none"),
            ("last_event_utc", "dateTime", "none"),
            ("customer_id", "string", "none"),
            ("customer_state", "string", "none"),
            ("customer_city", "string", "none"),
            ("product_id", "string", "none"),
            ("product_category_name_english", "string", "none"),
            ("seller_id", "string", "none"),
            ("seller_state", "string", "none"),
            ("item_qty", "int64", "sum"),
            ("unit_price", "double", "sum"),
            ("freight_value", "double", "sum"),
            ("total_amount", "double", "sum"),
            ("payment_type", "string", "none"),
            ("payment_installments", "int64", "none"),
            ("cancel_reason", "string", "none"),
            ("is_canceled", "boolean", "none"),
            ("is_delivered", "boolean", "none"),
            ("gold_updated_at", "dateTime", "none"),
        ],
    },
    {
        "model_name": "silver_quarantine_order_lifecycle_events",
        "schema": "silver",
        "item": "_quarantine_order_lifecycle_events",
        "description": "Streaming DQ quarantine isolating chaos-injected or contract-violating Eventstream events.",
        "columns": [
            ("event_id", "string", "none"),
            ("event_type", "string", "none"),
            ("event_timestamp", "string", "none"),
            ("order_id", "string", "none"),
            ("sim_tag", "string", "none"),
            ("customer_state", "string", "none"),
            ("unit_price", "double", "none"),
            ("is_chaos_injected", "boolean", "none"),
            ("dq_rejection_reason", "string", "none"),
            ("quarantined_at", "dateTime", "none"),
        ],
    },
]

# Acyclic star/constellation relationships (zero circular or ambiguous paths)
RELATIONSHIPS: list[dict[str, str]] = [
    {
        "name": "inv_snapshot_to_audit",
        "from_table": "ops_fact_table_inventory_snapshot",
        "from_col": "snapshot_id",
        "to_table": "ops_fact_pipeline_run_audit",
        "to_col": "snapshot_id",
    },
    {
        "name": "col_snapshot_to_audit",
        "from_table": "ops_fact_column_schema_snapshot",
        "from_col": "snapshot_id",
        "to_table": "ops_fact_pipeline_run_audit",
        "to_col": "snapshot_id",
    },
    {
        "name": "bronze_inv_to_audit",
        "from_table": "ops_fact_bronze_file_inventory",
        "from_col": "snapshot_id",
        "to_table": "ops_fact_pipeline_run_audit",
        "to_col": "snapshot_id",
    },
    {
        "name": "data_asset_to_domain",
        "from_table": "gov_dim_data_asset",
        "from_col": "domain_id",
        "to_table": "gov_dim_business_domain",
        "to_col": "domain_id",
    },
    {
        "name": "glossary_to_domain",
        "from_table": "gov_dim_business_glossary",
        "from_col": "domain_id",
        "to_table": "gov_dim_business_domain",
        "to_col": "domain_id",
    },
    {
        "name": "lineage_to_glossary",
        "from_table": "gov_bridge_glossary_column_lineage",
        "from_col": "term_id",
        "to_table": "gov_dim_business_glossary",
        "to_col": "term_id",
    },
    {
        "name": "col_catalog_to_asset",
        "from_table": "gov_dim_column_catalog",
        "from_col": "full_table_name",
        "to_table": "gov_dim_data_asset",
        "to_col": "full_name",
    },
    {
        "name": "inv_snapshot_to_asset",
        "from_table": "ops_fact_table_inventory_snapshot",
        "from_col": "full_name",
        "to_table": "gov_dim_data_asset",
        "to_col": "full_name",
    },
    {
        "name": "delta_trace_to_asset",
        "from_table": "ops_fact_delta_operation_trace",
        "from_col": "full_name",
        "to_table": "gov_dim_data_asset",
        "to_col": "full_name",
    },
]

# ==============================================================================
# 2. DEDICATED DAX MEASURES TABLE (_Metrics)
# ==============================================================================
LATEST_SNAP_VAR = (
    "VAR _LatestSnap =\n"
    "\t\t\t\tSELECTCOLUMNS(\n"
    "\t\t\t\t\tTOPN(1, ALL(ops_fact_pipeline_run_audit), ops_fact_pipeline_run_audit[run_started_at], DESC),\n"
    "\t\t\t\t\t\"snapshot_id\", ops_fact_pipeline_run_audit[snapshot_id]\n"
    "\t\t\t\t)"
)

METRICS: list[dict[str, str]] = [
    # --- 01 Executive Health ---
    {
        "name": "Latest Snapshot ID",
        "folder": "01 Executive Health",
        "format": "",
        "expr": "MAXX(TOPN(1, ALL(ops_fact_pipeline_run_audit), ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[snapshot_id])",
    },
    {
        "name": "Platform Health Score",
        "folder": "01 Executive Health",
        "format": "0",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[platform_health_score])",
    },
    {
        "name": "Latest Run Status",
        "folder": "01 Executive Health",
        "format": "",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[status])",
    },
    {
        "name": "Latest Financial Parity",
        "folder": "01 Executive Health",
        "format": "",
        "expr": (
            "VAR _flag = MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), IF(ops_fact_pipeline_run_audit[financial_parity_passed], 1, 0))\n"
            "\t\t\tRETURN IF(ISBLANK(_flag), \"N/A\", IF(_flag = 1, \"PASS\", \"FAIL\"))"
        ),
    },
    {
        "name": "Latest SCD2 Integrity",
        "folder": "01 Executive Health",
        "format": "",
        "expr": (
            "VAR _flag = MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), IF(ops_fact_pipeline_run_audit[scd2_integrity_passed], 1, 0))\n"
            "\t\t\tRETURN IF(ISBLANK(_flag), \"N/A\", IF(_flag = 1, \"PASS\", \"FAIL\"))"
        ),
    },
    {
        "name": "Latest Run Duration (sec)",
        "folder": "01 Executive Health",
        "format": "#,0.0",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[duration_seconds])",
    },
    {
        "name": "Total Quarantine Rows",
        "folder": "01 Executive Health",
        "format": "#,0",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[total_quarantine_rows])",
    },
    {
        "name": "Error Objects Count",
        "folder": "01 Executive Health",
        "format": "#,0",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[error_object_count])",
    },
    {
        "name": "Unreachable Bronze Folders",
        "folder": "01 Executive Health",
        "format": "#,0",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[unreachable_bronze_folders])",
    },
    {
        "name": "Latest Run Timestamp",
        "folder": "01 Executive Health",
        "format": "yyyy-mm-dd hh:nn",
        "expr": "MAXX(TOPN(1, ops_fact_pipeline_run_audit, ops_fact_pipeline_run_audit[run_started_at], DESC), ops_fact_pipeline_run_audit[run_started_at])",
    },
    # --- 02 Layer Inventory (Latest Snapshot Slice to Prevent Double Counting) ---
    {
        "name": "Total Tables (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_table_inventory_snapshot[full_name]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[object_type] = \"TABLE\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Views (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_table_inventory_snapshot[full_name]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[object_type] = \"VIEW\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Objects (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_table_inventory_snapshot[full_name]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Rows (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_table_inventory_snapshot[row_count]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[object_type] = \"TABLE\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Columns (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_table_inventory_snapshot[column_count]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Storage (MB)",
        "folder": "02 Layer Inventory",
        "format": "#,0.00",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_table_inventory_snapshot[size_mb]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[object_type] = \"TABLE\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Total Delta Files (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_table_inventory_snapshot[num_files]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[object_type] = \"TABLE\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Stale Objects Count",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_table_inventory_snapshot[full_name]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[freshness_sla_status] = \"Stale (>72h)\")\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Avg Hours Since Update",
        "folder": "02 Layer Inventory",
        "format": "#,0.0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tAVERAGE(ops_fact_table_inventory_snapshot[hours_since_last_update]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_table_inventory_snapshot[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Schema Columns (Latest)",
        "folder": "02 Layer Inventory",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tCOUNTROWS(ops_fact_column_schema_snapshot),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_column_schema_snapshot[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    # --- 03 Bronze Files ---
    {
        "name": "Bronze Folders Monitored",
        "folder": "03 Bronze Files",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_bronze_file_inventory[folder_path]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_bronze_file_inventory[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Bronze Total Files",
        "folder": "03 Bronze Files",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_bronze_file_inventory[file_count]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_bronze_file_inventory[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Bronze Total Size (MB)",
        "folder": "03 Bronze Files",
        "format": "#,0.00",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tSUM(ops_fact_bronze_file_inventory[total_size_mb]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_bronze_file_inventory[snapshot_id] IN _LatestSnap)\n"
            "\t\t\t)"
        ),
    },
    {
        "name": "Bronze Healthy Folders",
        "folder": "03 Bronze Files",
        "format": "#,0",
        "expr": (
            f"{LATEST_SNAP_VAR}\n"
            "\t\t\tRETURN CALCULATE(\n"
            "\t\t\t\tDISTINCTCOUNT(ops_fact_bronze_file_inventory[folder_path]),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_bronze_file_inventory[snapshot_id] IN _LatestSnap),\n"
            "\t\t\t\tKEEPFILTERS(ops_fact_bronze_file_inventory[folder_status] = \"OK\")\n"
            "\t\t\t)"
        ),
    },
    # --- 04 Delta Tracing & Logs ---
    {
        "name": "Total Delta Commits",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0",
        "expr": "COUNTROWS(ops_fact_delta_operation_trace)",
    },
    {
        "name": "Total Rows Inserted",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0",
        "expr": "SUM(ops_fact_delta_operation_trace[rows_inserted])",
    },
    {
        "name": "Total Rows Updated",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0",
        "expr": "SUM(ops_fact_delta_operation_trace[rows_updated])",
    },
    {
        "name": "Total Rows Deleted",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0",
        "expr": "SUM(ops_fact_delta_operation_trace[rows_deleted])",
    },
    {
        "name": "Total Data Written (MB)",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0.00",
        "expr": "DIVIDE(SUM(ops_fact_delta_operation_trace[bytes_written]), 1048576, 0)",
    },
    {
        "name": "Avg Commit Duration (sec)",
        "folder": "04 Delta Tracing & Logs",
        "format": "#,0.00",
        "expr": "DIVIDE(AVERAGE(ops_fact_delta_operation_trace[execution_time_ms]), 1000, 0)",
    },
    # --- 05 Governance & Glossary ---
    {
        "name": "Business Domains Count",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "DISTINCTCOUNT(gov_dim_business_domain[domain_id])",
    },
    {
        "name": "Governed Assets Count",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "DISTINCTCOUNT(gov_dim_data_asset[asset_id])",
    },
    {
        "name": "Documented Assets Count",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "CALCULATE(DISTINCTCOUNT(gov_dim_data_asset[asset_id]), KEEPFILTERS(gov_dim_data_asset[is_documented] = TRUE()))",
    },
    {
        "name": "Documentation Coverage %",
        "folder": "05 Governance & Glossary",
        "format": "0.0%",
        "expr": "DIVIDE([Documented Assets Count], [Governed Assets Count], 0)",
    },
    {
        "name": "Promoted Assets Count",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "CALCULATE(DISTINCTCOUNT(gov_dim_data_asset[asset_id]), KEEPFILTERS(gov_dim_data_asset[endorsement_status] = \"Promoted\"))",
    },
    {
        "name": "Approved Glossary KPIs",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "DISTINCTCOUNT(gov_dim_business_glossary[term_id])",
    },
    {
        "name": "Glossary Lineage Links",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "COUNTROWS(gov_bridge_glossary_column_lineage)",
    },
    {
        "name": "PII Candidate Columns",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "CALCULATE(COUNTROWS(gov_dim_column_catalog), KEEPFILTERS(gov_dim_column_catalog[is_pii_candidate] = TRUE()))",
    },
    {
        "name": "Cataloged Columns Count",
        "folder": "05 Governance & Glossary",
        "format": "#,0",
        "expr": "COUNTROWS(gov_dim_column_catalog)",
    },
    {
        "name": "Live Orders Count",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0",
        "expr": "COUNTROWS(gold_fact_live_orders)",
    },
    {
        "name": "Live Events Processed",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0",
        "expr": "SUM(gold_fact_live_orders[lifecycle_events_count])",
    },
    {
        "name": "Live Gross Revenue (BRL)",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0.00",
        "expr": "SUM(gold_fact_live_orders[total_amount])",
    },
    {
        "name": "Live Delivered Orders",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0",
        "expr": "CALCULATE(COUNTROWS(gold_fact_live_orders), KEEPFILTERS(gold_fact_live_orders[is_delivered] = TRUE()))",
    },
    {
        "name": "Live Canceled Orders",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0",
        "expr": "CALCULATE(COUNTROWS(gold_fact_live_orders), KEEPFILTERS(gold_fact_live_orders[is_canceled] = TRUE()))",
    },
    {
        "name": "Live Delivery Rate %",
        "folder": "06 Live Streaming Monitor",
        "format": "0.0%",
        "expr": "DIVIDE([Live Delivered Orders], [Live Orders Count], 0)",
    },
    {
        "name": "Live Cancel Rate %",
        "folder": "06 Live Streaming Monitor",
        "format": "0.0%",
        "expr": "DIVIDE([Live Canceled Orders], [Live Orders Count], 0)",
    },
    {
        "name": "Stream Quarantined Events",
        "folder": "06 Live Streaming Monitor",
        "format": "#,0",
        "expr": "COUNTROWS(silver_quarantine_order_lifecycle_events)",
    },
    {
        "name": "Stream DQ Pass Rate %",
        "folder": "06 Live Streaming Monitor",
        "format": "0.0%",
        "expr": "DIVIDE([Live Events Processed], [Live Events Processed] + [Stream Quarantined Events], 1)",
    },
]


# ==============================================================================
# 3. TMDL WRITERS (Strictly Pure Tabs '\t')
# ==============================================================================
def render_source_table_tmdl(tbl: dict[str, Any]) -> str:
    name = tbl["model_name"]
    lines = [
        f"table {name}",
        f"\tlineageTag: {det_guid('tbl::' + name)}",
        "",
    ]
    for col_name, dtype, summarize in tbl["columns"]:
        lines.extend([
            f"\tcolumn {col_name}",
            f"\t\tdataType: {dtype}",
            f"\t\tlineageTag: {det_guid('col::' + name + '.' + col_name)}",
            f"\t\tsummarizeBy: {summarize}",
            f"\t\tsourceColumn: {col_name}",
            "",
            "\t\tannotation SummarizationSetBy = Automatic",
            "",
        ])

    lines.extend([
        f"\tpartition {name} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = Sql.Database(SqlEndpointServer, LakehouseDatabase),",
        f'\t\t\t\t    TargetTable = Source{{[Schema="{tbl["schema"]}",Item="{tbl["item"]}"]}}[Data]',
        "\t\t\t\tin",
        "\t\t\t\t    TargetTable",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ])
    return "\n".join(lines)


def render_metrics_table_tmdl() -> str:
    lines = [
        "table _Metrics",
        f"\tlineageTag: {det_guid('tbl::_Metrics')}",
        "",
    ]
    for m in METRICS:
        mname = m["name"]
        quoted_m = f"'{mname}'" if (" " in mname or "%" in mname or "(" in mname or "&" in mname) else mname
        expr = m["expr"]
        if "\n" in expr:
            lines.append(f"\tmeasure {quoted_m} =")
            for eline in expr.splitlines():
                lines.append(f"\t\t\t{eline.lstrip()}")
        else:
            lines.append(f"\tmeasure {quoted_m} = {expr}")
        if m["format"]:
            lines.append(f"\t\tformatString: {m['format']}")
        lines.extend([
            f"\t\tdisplayFolder: {m['folder']}",
            f"\t\tlineageTag: {det_guid('msr::' + mname)}",
            "",
        ])

    # Hidden empty placeholder column so Power BI recognizes _Metrics cleanly as a Measures table
    lines.extend([
        "\tcolumn _Placeholder",
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {det_guid('col::_Metrics._Placeholder')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: _Placeholder",
        "",
        "\tpartition _Metrics = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        '\t\t\t\t    Source = #table(type table [_Placeholder = text], {})',
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ])
    return "\n".join(lines)


def render_relationships_tmdl() -> str:
    lines: list[str] = []
    for rel in RELATIONSHIPS:
        lines.extend([
            f"relationship {det_guid('rel::' + rel['name'])}",
            f"\tfromColumn: {rel['from_table']}.{rel['from_col']}",
            f"\ttoColumn: {rel['to_table']}.{rel['to_col']}",
            "",
        ])
    return "\n".join(lines)


def render_expressions_tmdl(server: str, database: str) -> str:
    return "\n".join([
        f'expression SqlEndpointServer = "{server}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {det_guid('expr::SqlEndpointServer')}",
        "",
        "\tannotation PBI_NavigationStepName = Navigation",
        "",
        f'expression LakehouseDatabase = "{database}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {det_guid('expr::LakehouseDatabase')}",
        "",
        "\tannotation PBI_NavigationStepName = Navigation",
        "",
    ])


def render_model_tmdl() -> str:
    table_names = ["_Metrics"] + [t["model_name"] for t in SOURCE_TABLES]
    lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
    ]
    for tname in table_names:
        lines.append(f"ref table {tname}")
    lines.extend([
        "",
        "ref expression SqlEndpointServer",
        "ref expression LakehouseDatabase",
        "",
        "ref cultureInfo en-US",
        "",
    ])
    return "\n".join(lines)


def render_database_tmdl() -> str:
    return "\n".join([
        "database",
        "\tcompatibilityLevel: 1567",
        "",
    ])


def render_culture_tmdl() -> str:
    return "\n".join([
        "cultureInfo en-US",
        "",
    ])


# ==============================================================================
# 4. PBIR-LEGACY VISUAL & REPORT BUILDERS (4 Non-Overlapping 1280x720 Pages)
# ==============================================================================
def field_col(source_alias: str, prop: str) -> dict[str, Any]:
    return {
        "Column": {
            "Expression": {"SourceRef": {"Source": source_alias}},
            "Property": prop,
        }
    }


def field_msr(source_alias: str, prop: str) -> dict[str, Any]:
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Source": source_alias}},
            "Property": prop,
        }
    }


def _vc_shell(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    tab_order: int,
    visual_type: str,
    projections: dict[str, list[dict[str, Any]]],
    select_items: list[dict[str, Any]],
    from_entities: list[tuple[str, str]],
    title: str | None = None,
    objects: dict[str, Any] | None = None,
    vc_objects: dict[str, Any] | None = None,
    hidden: bool = False,
) -> dict[str, Any]:
    single_visual: dict[str, Any] = {
        "visualType": visual_type,
        "projections": projections,
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": alias, "Entity": entity, "Type": 0} for alias, entity in from_entities],
            "Select": select_items,
        },
        "drillFilterOtherVisuals": True,
    }
    if hidden:
        single_visual["display"] = {"mode": "hidden"}
    if objects:
        single_visual["objects"] = objects
    default_vc = {
        "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#DCE6F7'"}}}}}, "radius": {"expr": {"Literal": {"Value": "12D"}}}}}],
        "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#020B26'"}}}}}, "preset": {"expr": {"Literal": {"Value": "'BottomRight'"}}}, "transparency": {"expr": {"Literal": {"Value": "90D"}}}}}],
    }
    if title is not None:
        default_vc["title"] = [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0B1F5C'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "11D"}}},
            }
        }]
    if vc_objects:
        default_vc.update(vc_objects)
    single_visual["vcObjects"] = default_vc

    cfg = {
        "name": vid,
        "layouts": [{
            "id": 0,
            "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": tab_order},
        }],
        "singleVisual": single_visual,
    }
    return {
        "config": json.dumps(cfg, separators=(",", ":")),
        "filters": "[]",
        "height": float(h),
        "width": float(w),
        "x": float(x),
        "y": float(y),
        "z": float(z),
    }


def build_olist_svg_background(title: str, subtitle: str, badge: str) -> str:
    """Generate a crisp 1600x900 Olist-branded SVG page background with compact header + nav bar strip."""
    def _esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PAGE_WIDTH} {PAGE_HEIGHT}" width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}">
  <defs>
    <style>
      @media (prefers-reduced-motion: reduce) {{
        .anim-pulse, .anim-beam, .anim-glow {{ animation: none; display: none; }}
      }}
    </style>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#EEF3FB"/>
      <stop offset="55%" stop-color="#F6F9FE"/>
      <stop offset="100%" stop-color="#E9F0FB"/>
    </linearGradient>
    <linearGradient id="hdrGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#020B26"/>
      <stop offset="50%" stop-color="#081C5C"/>
      <stop offset="100%" stop-color="#030E32"/>
    </linearGradient>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1456F1"/>
      <stop offset="45%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0.25"/>
    </linearGradient>
    <linearGradient id="beamGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0"/>
      <stop offset="50%" stop-color="#7DD3FC" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#38BDF8" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="pillGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1456F1"/>
      <stop offset="100%" stop-color="#2563EB"/>
    </linearGradient>
    <radialGradient id="blueGlowL" cx="0.12" cy="0.06" r="0.35">
      <stop offset="0%" stop-color="#1456F1" stop-opacity="0.44"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="blueGlowR" cx="0.92" cy="0.08" r="0.28">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dotGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="#CBD8EE" opacity="0.45"/>
    </pattern>
    <filter id="pillShadow" x="-15%" y="-30%" width="130%" height="180%">
      <feDropShadow dx="0" dy="3" stdDeviation="6" flood-color="#1456F1" flood-opacity="0.55"/>
    </filter>
    <clipPath id="beamClip">
      <rect x="0" y="71" width="{PAGE_WIDTH}" height="4"/>
    </clipPath>
  </defs>

  <!-- Airy cool-ice canvas + subtle architectural dot grid -->
  <rect width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}" fill="url(#bgGrad)"/>
  <rect y="122" width="{PAGE_WIDTH}" height="{PAGE_HEIGHT - 122}" fill="url(#dotGrid)"/>

  <!-- Subtle decorative corner geometry -->
  <path d="M0 900 L0 790 Q120 865 260 900 Z" fill="#1456F1" opacity="0.035"/>
  <path d="M1600 900 L1600 760 Q1440 855 1280 900 Z" fill="#06B6D4" opacity="0.04"/>

  <!-- Olist Midnight Navy Compact Hero Header (y=0..74) -->
  <rect x="0" y="0" width="{PAGE_WIDTH}" height="74" fill="url(#hdrGrad)"/>
  <rect class="anim-glow" x="0" y="0" width="{PAGE_WIDTH}" height="74" fill="url(#blueGlowL)">
    <animate attributeName="opacity" values="0.72;1;0.72" dur="7s" repeatCount="indefinite"/>
  </rect>
  <rect x="0" y="0" width="{PAGE_WIDTH}" height="74" fill="url(#blueGlowR)"/>
  <rect x="0" y="72" width="{PAGE_WIDTH}" height="2.5" fill="url(#accentLine)"/>

  <!-- Sub-header Navigation Bar Strip (y=74..122) -->
  <rect x="0" y="74" width="{PAGE_WIDTH}" height="48" fill="#06143E"/>
  <line x1="0" y1="121.5" x2="{PAGE_WIDTH}" y2="121.5" stroke="#1E3A8A" stroke-width="1"/>
  <line x1="238" y1="84" x2="238" y2="112" stroke="#1E3A8A" stroke-width="1.2"/>

  <!-- Medallion Data-Stream Shimmer Beam -->
  <g clip-path="url(#beamClip)">
    <rect class="anim-beam" x="-220" y="71.5" width="220" height="3.5" rx="1.75" fill="url(#beamGrad)">
      <animate attributeName="x" from="-220" to="1600" dur="6.5s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- Vector Olist Brand Logo Mark + Wordmark -->
  <g transform="translate(28, 15)">
    <rect x="0" y="2" width="38" height="38" rx="10" fill="url(#pillGrad)" filter="url(#pillShadow)"/>
    <circle cx="19" cy="21" r="9" fill="none" stroke="#FFFFFF" stroke-width="4"/>
    <circle cx="27" cy="12" r="2.4" fill="#38BDF8"/>
    <text x="49" y="31" fill="#FFFFFF" font-family="Segoe UI, Arial, sans-serif" font-size="28" font-weight="800" letter-spacing="-0.8">olist</text>
  </g>

  <!-- Vertical separator -->
  <line x1="164" y1="16" x2="164" y2="58" stroke="#334E88" stroke-width="1.5"/>

  <!-- Page Title & Subtitle -->
  <text x="184" y="34" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="19.5" font-weight="700">{_esc(title)}</text>
  <text x="184" y="56" fill="#9FB5E0" font-family="Segoe UI, Arial, sans-serif" font-size="12">{_esc(subtitle)}</text>

  <!-- Glowing Olist Status Pill (left of Filter Toggle Button) -->
  <g transform="translate(1148, 19)">
    <rect x="0" y="0" width="242" height="36" rx="18" fill="#0D2566" stroke="#2563EB" stroke-width="1.2"/>
    <circle class="anim-pulse" cx="20" cy="18" r="4.5" fill="none" stroke="#34D399" stroke-width="1.6">
      <animate attributeName="r" values="4.5;11;11" dur="2.8s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0;0" dur="2.8s" repeatCount="indefinite"/>
    </circle>
    <circle cx="20" cy="18" r="4.5" fill="#34D399"/>
    <text x="34" y="22.5" fill="#E2EEFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="600" letter-spacing="0.7">{_esc(badge)}</text>
  </g>
</svg>
"""


def build_landing_svg_background() -> str:
    """Generate the 1600x900 animated Olist Store Business-to-Governance Landing Page SVG."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PAGE_WIDTH} {PAGE_HEIGHT}" width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}">
  <defs>
    <style>
      @media (prefers-reduced-motion: reduce) {{
        .anim-pkt, .anim-pulse, .anim-beam {{ animation: none; display: none; }}
      }}
    </style>
    <linearGradient id="landBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#EEF3FB"/>
      <stop offset="55%" stop-color="#F6F9FE"/>
      <stop offset="100%" stop-color="#E9F0FB"/>
    </linearGradient>
    <linearGradient id="landHero" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#020B26"/>
      <stop offset="55%" stop-color="#07194E"/>
      <stop offset="100%" stop-color="#0B2A7A"/>
    </linearGradient>
    <radialGradient id="landGlow1" cx="0.16" cy="0.22" r="0.45">
      <stop offset="0%" stop-color="#1456F1" stop-opacity="0.42"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="landGlow2" cx="0.82" cy="0.45" r="0.38">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="landPill" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1456F1"/>
      <stop offset="100%" stop-color="#2563EB"/>
    </linearGradient>
    <linearGradient id="conduitGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="50%" stop-color="#10B981"/>
      <stop offset="100%" stop-color="#60A5FA"/>
    </linearGradient>
    <pattern id="landGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="#CBD8EE" opacity="0.45"/>
    </pattern>
    <filter id="landShadow" x="-15%" y="-25%" width="130%" height="160%">
      <feDropShadow dx="0" dy="4" stdDeviation="8" flood-color="#1456F1" flood-opacity="0.45"/>
    </filter>
  </defs>

  <!-- Lower airy ice canvas -->
  <rect width="{PAGE_WIDTH}" height="{PAGE_HEIGHT}" fill="url(#landBg)"/>
  <rect y="430" width="{PAGE_WIDTH}" height="470" fill="url(#landGrid)"/>

  <!-- Upper Olist Midnight Navy Hero with curved transition -->
  <path d="M0 0 H1600 V414 Q1200 442 800 424 Q400 406 0 430 Z" fill="url(#landHero)"/>
  <path d="M0 0 H1600 V414 Q1200 442 800 424 Q400 406 0 430 Z" fill="url(#landGlow1)"/>
  <path d="M0 0 H1600 V414 Q1200 442 800 424 Q400 406 0 430 Z" fill="url(#landGlow2)"/>

  <!-- Top Bar Brand Logo & Live Telemetry Pill -->
  <g transform="translate(28, 22)">
    <rect x="0" y="2" width="42" height="42" rx="12" fill="url(#landPill)" filter="url(#landShadow)"/>
    <circle cx="21" cy="23" r="10" fill="none" stroke="#FFFFFF" stroke-width="4.2"/>
    <circle cx="29.5" cy="13.5" r="2.7" fill="#38BDF8"/>
    <text x="55" y="34" fill="#FFFFFF" font-family="Segoe UI, Arial, sans-serif" font-size="31" font-weight="800" letter-spacing="-0.8">olist</text>
  </g>
  <line x1="172" y1="24" x2="172" y2="66" stroke="#334E88" stroke-width="1.5"/>
  <text x="192" y="42" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="16" font-weight="700">Retail Lakehouse Platform</text>
  <text x="192" y="61" fill="#9FB5E0" font-family="Segoe UI, Arial, sans-serif" font-size="12">Data Engineering Observability &amp; Multi-Domain Governance Hub</text>

  <g transform="translate(1254, 26)">
    <rect x="0" y="0" width="318" height="38" rx="19" fill="#0D2566" stroke="#2563EB" stroke-width="1.2"/>
    <circle class="anim-pulse" cx="22" cy="19" r="4.5" fill="none" stroke="#34D399" stroke-width="1.6">
      <animate attributeName="r" values="4.5;11;11" dur="2.8s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0;0" dur="2.8s" repeatCount="indefinite"/>
    </circle>
    <circle cx="22" cy="19" r="4.5" fill="#34D399"/>
    <text x="38" y="23.5" fill="#E2EEFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="600" letter-spacing="0.7">PLATFORM LIVE · HEALTH &amp; GOVERNANCE</text>
  </g>

  <!-- Left Narrative Hero Copy (x=28..572) -->
  <text x="28" y="150" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="31" font-weight="700">From Olist Store Operations</text>
  <text x="28" y="190" fill="#60A5FA" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="31" font-weight="700">to Trusted Data Governance</text>
  <text x="28" y="230" fill="#CBD9F5" font-family="Segoe UI, Arial, sans-serif" font-size="14">End-to-end observability uniting Olist orders, BSON reviews, and B2B</text>
  <text x="28" y="252" fill="#CBD9F5" font-family="Segoe UI, Arial, sans-serif" font-size="14">funnel analytics with automated financial parity, SCD2, and OneLake security.</text>

  <!-- 3 Compact Platform Pillar Badges -->
  <g transform="translate(28, 286)">
    <rect x="0" y="0" width="166" height="62" rx="12" fill="#0D2566" fill-opacity="0.75" stroke="#2563EB" stroke-opacity="0.65"/>
    <text x="16" y="27" fill="#38BDF8" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="700">1.66M+ Rows</text>
    <text x="16" y="47" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">11 Medallion Entities</text>

    <rect x="180" y="0" width="176" height="62" rx="12" fill="#0D2566" fill-opacity="0.75" stroke="#10B981" stroke-opacity="0.6"/>
    <text x="196" y="27" fill="#34D399" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="700">100% Parity</text>
    <text x="196" y="47" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">Silver vs Gold + SCD2</text>

    <rect x="370" y="0" width="166" height="62" rx="12" fill="#0D2566" fill-opacity="0.75" stroke="#6366F1" stroke-opacity="0.65"/>
    <text x="386" y="27" fill="#A5B4FC" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="700">4 Roles · 25 KPIs</text>
    <text x="386" y="47" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">OneLake Security &amp; PII</text>
  </g>

  <!-- Right Animated Business-to-Governance Flow Simulation (x=600..1572, y=104..394) -->
  <g transform="translate(600, 102)">
    <rect x="0" y="0" width="972" height="288" rx="18" fill="#041136" fill-opacity="0.88" stroke="#1D4ED8" stroke-opacity="0.55" stroke-width="1.5"/>
    <text x="24" y="30" fill="#9FB5E0" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="600" letter-spacing="0.9">LIVE LAKEHOUSE TELEMETRY &amp; GOVERNANCE SIMULATION</text>
    <circle cx="944" cy="25" r="4" fill="#34D399"/>

    <!-- Curved Data Conduits (drawn behind nodes) -->
    <path id="c1" d="M222 146 C250 146, 246 146, 272 146" fill="none" stroke="url(#conduitGrad)" stroke-width="2.5" stroke-opacity="0.55"/>
    <path id="c2" d="M472 146 C500 146, 496 146, 522 146" fill="none" stroke="url(#conduitGrad)" stroke-width="2.5" stroke-opacity="0.55"/>
    <path id="c3" d="M722 146 C750 146, 746 146, 772 146" fill="none" stroke="url(#conduitGrad)" stroke-width="2.5" stroke-opacity="0.55"/>
    <!-- Quarantine bypass arc below Gate -->
    <path id="cQuar" d="M372 208 Q497 262 622 208" fill="none" stroke="#F59E0B" stroke-width="1.8" stroke-dasharray="5 5" stroke-opacity="0.7"/>
    <text x="497" y="252" text-anchor="middle" fill="#FCD34D" font-family="Segoe UI, Arial, sans-serif" font-size="10.5">Quarantine Triage &amp; Audit Trace</text>

    <!-- Animated Glowing Data Packets -->
    <circle class="anim-pkt" r="4.5" fill="#38BDF8">
      <animateMotion dur="1.8s" repeatCount="indefinite" path="M222 146 L272 146"/>
    </circle>
    <circle class="anim-pkt" r="4.5" fill="#34D399">
      <animateMotion dur="1.8s" begin="0.5s" repeatCount="indefinite" path="M472 146 L522 146"/>
    </circle>
    <circle class="anim-pkt" r="4.5" fill="#60A5FA">
      <animateMotion dur="1.8s" begin="1.0s" repeatCount="indefinite" path="M722 146 L772 146"/>
    </circle>
    <circle class="anim-pkt" r="3.5" fill="#F59E0B">
      <animateMotion dur="2.8s" repeatCount="indefinite" path="M372 208 Q497 262 622 208"/>
    </circle>

    <!-- Node 1: Olist Business Sources -->
    <g transform="translate(22, 62)">
      <rect x="0" y="0" width="200" height="146" rx="14" fill="#0B2261" stroke="#38BDF8" stroke-opacity="0.6"/>
      <rect x="0" y="0" width="200" height="5" rx="2.5" fill="#38BDF8"/>
      <text x="16" y="34" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="14" font-weight="700">1. Olist Sources</text>
      <text x="16" y="58" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· SQL Server (10 Tables)</text>
      <text x="16" y="78" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· MongoDB (99.2K Reviews)</text>
      <text x="16" y="98" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Eventstream Live</text>
      <rect x="16" y="112" width="168" height="22" rx="11" fill="#1456F1" fill-opacity="0.45"/>
      <text x="100" y="127" text-anchor="middle" fill="#E0F2FE" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="600">ADLS Gen2 + Shortcuts</text>
    </g>

    <!-- Node 2: Data Quality Gate -->
    <g transform="translate(272, 62)">
      <rect x="0" y="0" width="200" height="146" rx="14" fill="#0B2261" stroke="#10B981" stroke-opacity="0.65"/>
      <rect x="0" y="0" width="200" height="5" rx="2.5" fill="#10B981"/>
      <text x="16" y="34" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="14" font-weight="700">2. Quality Gate</text>
      <text x="16" y="58" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Financial Parity Check</text>
      <text x="16" y="78" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· SCD Type 2 Integrity</text>
      <text x="16" y="98" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Zero Silent Drops</text>
      <rect x="16" y="112" width="168" height="22" rx="11" fill="#065F46" fill-opacity="0.7"/>
      <text x="100" y="127" text-anchor="middle" fill="#A7F3D0" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="600">Delta ACID Verified</text>
    </g>

    <!-- Node 3: Governance & Security -->
    <g transform="translate(522, 62)">
      <rect x="0" y="0" width="200" height="146" rx="14" fill="#0B2261" stroke="#6366F1" stroke-opacity="0.65"/>
      <rect x="0" y="0" width="200" height="5" rx="2.5" fill="#6366F1"/>
      <text x="16" y="34" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="14" font-weight="700">3. Governance</text>
      <text x="16" y="58" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· 4 OneLake Security Roles</text>
      <text x="16" y="78" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· 25 Bilingual KPIs</text>
      <text x="16" y="98" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· PII &amp; Column Lineage</text>
      <rect x="16" y="112" width="168" height="22" rx="11" fill="#312E81" fill-opacity="0.75"/>
      <text x="100" y="127" text-anchor="middle" fill="#C7D2FE" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="600">gov.* Catalog Active</text>
    </g>

    <!-- Node 4: Executive Observability -->
    <g transform="translate(772, 62)">
      <rect x="0" y="0" width="178" height="146" rx="14" fill="#0B2261" stroke="#1456F1" stroke-opacity="0.8"/>
      <rect x="0" y="0" width="178" height="5" rx="2.5" fill="#1456F1"/>
      <text x="16" y="34" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="14" font-weight="700">4. Observability</text>
      <text x="16" y="58" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Health Score Trend</text>
      <text x="16" y="78" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Schema &amp; Bronze SLA</text>
      <text x="16" y="98" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">· Delta Commit Trace</text>
      <rect x="16" y="112" width="146" height="22" rx="11" fill="#1456F1" fill-opacity="0.75"/>
      <text x="89" y="127" text-anchor="middle" fill="#FFFFFF" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="600">5 Live Dashboards</text>
    </g>
  </g>
</svg>
"""


def build_portal_card_svg(
    badge_text: str,
    title: str,
    desc1: str,
    desc2: str,
    meta_tag: str,
    accent: str,
    tint: str,
    icon_paths: str,
) -> str:
    """Generate a clickable 296x276 Dashboard Portal Card SVG for the Landing Page."""
    def _esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 296 276" width="296" height="276">
  <defs>
    <filter id="cardDrop" x="-5%" y="-5%" width="110%" height="115%">
      <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#020B26" flood-opacity="0.08"/>
    </filter>
    <clipPath id="cardClip">
      <rect x="2" y="2" width="292" height="272" rx="16"/>
    </clipPath>
  </defs>
  <rect x="2" y="2" width="292" height="272" rx="16" fill="#FFFFFF" stroke="#D6E2F6" stroke-width="1.5" filter="url(#cardDrop)"/>
  <g clip-path="url(#cardClip)">
    <rect x="2" y="2" width="292" height="6" fill="{accent}"/>
  </g>

  <!-- Tinted Vector Icon Badge -->
  <rect x="20" y="24" width="44" height="44" rx="12" fill="{tint}" stroke="{accent}" stroke-opacity="0.25" stroke-width="1.2"/>
  <g transform="translate(20, 24)" stroke="{accent}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
    {icon_paths}
  </g>

  <!-- Dashboard Tag Pill -->
  <rect x="164" y="34" width="112" height="24" rx="12" fill="{tint}"/>
  <text x="220" y="50" text-anchor="middle" fill="{accent}" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="9.5" font-weight="700" letter-spacing="0.4">{_esc(badge_text)}</text>

  <!-- Card Title & Description -->
  <text x="20" y="100" fill="#0B1F5C" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="16.5" font-weight="700">{_esc(title)}</text>
  <text x="20" y="128" fill="#334E88" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">{_esc(desc1)}</text>
  <text x="20" y="148" fill="#334E88" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">{_esc(desc2)}</text>

  <!-- Divider & Metadata Pill -->
  <line x1="20" y1="174" x2="276" y2="174" stroke="#E8EFFA" stroke-width="1.2"/>
  <text x="20" y="198" fill="#475569" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="11" font-weight="600">{_esc(meta_tag)}</text>

  <!-- Action CTA Pill -->
  <rect x="20" y="218" width="256" height="36" rx="18" fill="#1456F1"/>
  <text x="138" y="241" text-anchor="middle" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="12.5" font-weight="700">Open Dashboard</text>
  <path d="M202 236 H216 M211 231 L216 236 L211 241" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def build_nav_pill_svg(label: str, width: int, active: bool = False, kind: str = "tab") -> str:
    """Generate crisp 34px-tall SVG navigation buttons (Back, Home, and Page Tabs)."""
    def _esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    if kind == "back":
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 34" width="{width}" height="34">
  <rect x="1" y="1" width="{width - 2}" height="32" rx="16" fill="#0D2566" stroke="#38BDF8" stroke-opacity="0.65" stroke-width="1.2"/>
  <path d="M26 17 H14 M19 12 L14 17 L19 22" fill="none" stroke="#38BDF8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="36" y="21.5" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="12" font-weight="600">{_esc(label)}</text>
</svg>
"""
    if kind == "home":
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 34" width="{width}" height="34">
  <rect x="1" y="1" width="{width - 2}" height="32" rx="16" fill="#0D2566" stroke="#38BDF8" stroke-opacity="0.65" stroke-width="1.2"/>
  <path d="M15 17 L22 11 L29 17 M17 16 V23 H21 V19 H23 V23 H27 V16" fill="none" stroke="#38BDF8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="37" y="21.5" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="12" font-weight="600">{_esc(label)}</text>
</svg>
"""

    fill = "#1456F1" if active else "#0A1E54"
    stroke = "#38BDF8" if active else "#1E3A8A"
    text_color = "#FFFFFF" if active else "#B8D0FA"
    indicator = f'<rect x="16" y="29" width="{width - 32}" height="2.5" rx="1.25" fill="#38BDF8"/>' if active else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 34" width="{width}" height="34">
  <rect x="1" y="1" width="{width - 2}" height="32" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>
  {indicator}
  <text x="{width / 2}" y="21" text-anchor="middle" fill="{text_color}" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="12" font-weight="{"700" if active else "600"}">{_esc(label)}</text>
</svg>
"""


def make_svg_nav_button(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    svg_name: str,
    link_type: str,
    target_page_id: str | None = None,
) -> dict[str, Any]:
    """Create a transparent SVG image button wired to Power BI PageNavigation or Back."""
    vlink: dict[str, Any] = {
        "show": {"expr": {"Literal": {"Value": "true"}}},
        "type": {"expr": {"Literal": {"Value": f"'{link_type}'"}}},
    }
    if link_type == "PageNavigation" and target_page_id:
        vlink["navigationSection"] = {"expr": {"Literal": {"Value": f"'{target_page_id}'"}}}

    cfg = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "image",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [{
                    "properties": {
                        "imageUrl": {
                            "expr": {
                                "ResourcePackageItem": {
                                    "PackageName": "RegisteredResources",
                                    "PackageType": 1,
                                    "ItemName": svg_name,
                                }
                            }
                        }
                    }
                }],
                "imageScaling": [{"properties": {"imageScalingType": {"expr": {"Literal": {"Value": "'Fit'"}}}}}],
            },
            "vcObjects": {
                "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "visualLink": [{"properties": vlink}],
            },
        },
    }
    return {
        "config": json.dumps(cfg, separators=(",", ":")),
        "filters": "[]",
        "height": float(h),
        "width": float(w),
        "x": float(x),
        "y": float(y),
        "z": float(z),
    }


def build_filter_drawer_svg() -> str:
    """Generate a rich Olist brand-gradient slide-out filter drawer background SVG (388x754)."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 388 754" width="388" height="754">
  <defs>
    <linearGradient id="drawerGrad" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0%" stop-color="#020B26"/>
      <stop offset="48%" stop-color="#0A2472"/>
      <stop offset="100%" stop-color="#1456F1"/>
    </linearGradient>
    <radialGradient id="drawerGlow" cx="0.85" cy="0.08" r="0.65">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="drawerStroke" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0.5"/>
    </linearGradient>
    <linearGradient id="leftSheen" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0"/>
      <stop offset="50%" stop-color="#7DD3FC" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#1456F1" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="384" height="750" rx="18" fill="url(#drawerGrad)" stroke="url(#drawerStroke)" stroke-width="2"/>
  <rect x="2" y="2" width="384" height="750" rx="18" fill="url(#drawerGlow)"/>
  <rect x="2" y="96" width="2.5" height="560" rx="1.25" fill="url(#leftSheen)"/>
  <line x1="22" y1="78" x2="366" y2="78" stroke="#38BDF8" stroke-opacity="0.35" stroke-width="1"/>
  <circle cx="32" cy="36" r="5" fill="none" stroke="#38BDF8" stroke-width="1.5">
    <animate attributeName="r" values="5;10.5;10.5" dur="3s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.75;0;0" dur="3s" repeatCount="indefinite"/>
  </circle>
  <circle cx="32" cy="36" r="5" fill="#38BDF8"/>
  <text x="46" y="42" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="17" font-weight="700" letter-spacing="0.5">FILTERS</text>
  <text x="24" y="64" fill="#B8D0FA" font-family="Segoe UI, Arial, sans-serif" font-size="11.5">Slice live lakehouse metrics across all visuals</text>
  <line x1="22" y1="704" x2="366" y2="704" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="1"/>
  <text x="24" y="732" fill="#DCEAFF" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="600">olist · Retail Lakehouse Observability</text>
</svg>
"""


FILTER_BTN_SVG = "olist_btn_filters.svg"
CLOSE_BTN_SVG = "olist_btn_close.svg"


def build_filter_btn_svg() -> str:
    """Bespoke glowing Olist Royal Blue pill button with vector filter-sliders icon & subtle sheen (164x42)."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 164 42" width="164" height="42">
  <defs>
    <linearGradient id="fbGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1456F1"/>
      <stop offset="100%" stop-color="#2563EB"/>
    </linearGradient>
    <linearGradient id="fbSheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="fbClip">
      <rect x="2" y="2" width="160" height="38" rx="19"/>
    </clipPath>
  </defs>
  <rect x="1.5" y="1.5" width="161" height="39" rx="19.5" fill="url(#fbGrad)" stroke="#60A5FA" stroke-width="1.5"/>
  <g clip-path="url(#fbClip)">
    <rect x="-60" y="0" width="54" height="42" fill="url(#fbSheen)">
      <animate attributeName="x" from="-60" to="220" dur="5.5s" repeatCount="indefinite"/>
    </rect>
  </g>
  <!-- Custom vector funnel/sliders icon -->
  <g transform="translate(20, 11)" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none">
    <line x1="2" y1="4" x2="18" y2="4"/>
    <circle cx="7" cy="4" r="2.2" fill="#38BDF8" stroke="#FFFFFF" stroke-width="1.6"/>
    <line x1="2" y1="10" x2="18" y2="10"/>
    <circle cx="13.5" cy="10" r="2.2" fill="#38BDF8" stroke="#FFFFFF" stroke-width="1.6"/>
    <line x1="2" y1="16" x2="18" y2="16"/>
    <circle cx="8.5" cy="16" r="2.2" fill="#38BDF8" stroke="#FFFFFF" stroke-width="1.6"/>
  </g>
  <text x="50" y="26" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="13.5" font-weight="700" letter-spacing="0.3">Filters</text>
  <!-- Sleek chevron -->
  <path d="M134 18 L140 24 L146 18" fill="none" stroke="#BFDBFE" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def build_close_btn_svg() -> str:
    """Bespoke Olist Navy translucent Close pill with crisp vector X icon (104x36)."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 104 36" width="104" height="36">
  <rect x="1.5" y="1.5" width="101" height="33" rx="16.5" fill="#07194E" stroke="#38BDF8" stroke-width="1.4"/>
  <g transform="translate(18, 11)" stroke="#38BDF8" stroke-width="2.2" stroke-linecap="round">
    <line x1="1" y1="1" x2="13" y2="13"/>
    <line x1="13" y1="1" x2="1" y2="13"/>
  </g>
  <text x="41" y="22.5" fill="#FFFFFF" font-family="Segoe UI Semibold, Segoe UI, Arial, sans-serif" font-size="12.5" font-weight="600">Close</text>
</svg>
"""


# 23 bespoke minimalist vector SVG icons for KPI cards: (filename, bg_tint, stroke_color, inner_svg_paths)
CARD_ICON_SPECS: dict[str, tuple[str, str, str]] = {
    "icon_health.svg": ("#E8F0FE", "#1456F1", '<path d="M22 8 L33 12 V21 C33 28 28 33 22 36 C16 33 11 28 11 21 V12 Z" fill="none"/><polyline points="15,22 19,22 21,17 24,26 26,22 29,22" fill="none" stroke-dasharray="32"><animate attributeName="stroke-dashoffset" values="32;0;0" keyTimes="0;0.45;1" dur="3.2s" repeatCount="indefinite"/></polyline>'),
    "icon_parity.svg": ("#ECFDF5", "#10B981", '<circle cx="22" cy="22" r="12" fill="none"/><polyline points="16.5,22.5 20.5,26.5 28,18" fill="none"/>'),
    "icon_scd2.svg": ("#ECFDF5", "#10B981", '<circle cx="22" cy="22" r="11" fill="none"/><polyline points="22,15 22,22 27,25" fill="none"/><path d="M13 13 L10 16 M31 13 L34 16" fill="none"/>'),
    "icon_quarantine.svg": ("#FEF3C7", "#D97706", '<path d="M22 10 L34 32 H10 Z" fill="none"/><line x1="22" y1="18" x2="22" y2="24"/><circle cx="22" cy="28" r="1" fill="#D97706"/>'),
    "icon_tables.svg": ("#E8F0FE", "#1456F1", '<ellipse cx="22" cy="14" rx="10" ry="4" fill="none"/><path d="M12 14 V29 C12 31.2 16.5 33 22 33 C27.5 33 32 31.2 32 29 V14" fill="none"/><path d="M12 21.5 C12 23.7 16.5 25.5 22 25.5 C27.5 25.5 32 23.7 32 21.5" fill="none"/>'),
    "icon_views.svg": ("#ECFEFF", "#06B6D4", '<path d="M9 22 C13 15 17 13 22 13 C27 13 31 15 35 22 C31 29 27 31 22 31 C17 31 13 29 9 22 Z" fill="none"/><circle cx="22" cy="22" r="4" fill="none"/>'),
    "icon_rows.svg": ("#EEF2FF", "#6366F1", '<line x1="12" y1="15" x2="32" y2="15"/><line x1="12" y1="22" x2="32" y2="22"/><line x1="12" y1="29" x2="26" y2="29"/>'),
    "icon_columns.svg": ("#E8F0FE", "#1456F1", '<rect x="11" y="12" width="22" height="20" rx="3" fill="none"/><line x1="18.3" y1="12" x2="18.3" y2="32"/><line x1="25.6" y1="12" x2="25.6" y2="32"/>'),
    "icon_storage.svg": ("#ECFEFF", "#0284C7", '<path d="M15 30 H30 C32.8 30 35 27.8 35 25 C35 22.5 33.2 20.5 30.8 20.1 C30.1 15.5 26.2 12 21.5 12 C16.3 12 12 16.2 12 21.4 C12 21.7 12 22 12.1 22.3 C10.3 23.1 9 24.9 9 27 C9 28.7 11.7 30 15 30 Z" fill="none"/>'),
    "icon_objects.svg": ("#E8F0FE", "#1456F1", '<polygon points="22,10 33,16 33,28 22,34 11,28 11,16" fill="none"/><polyline points="11,16 22,22 33,16" fill="none"/><line x1="22" y1="22" x2="22" y2="34"/>'),
    "icon_files.svg": ("#ECFEFF", "#06B6D4", '<path d="M11 14 H19 L22 17 H33 V30 H11 Z" fill="none"/>'),
    "icon_cloud_size.svg": ("#EEF2FF", "#6366F1", '<rect x="12" y="13" width="20" height="7" rx="2" fill="none"/><rect x="12" y="24" width="20" height="7" rx="2" fill="none"/><circle cx="16" cy="16.5" r="1" fill="#6366F1"/><circle cx="16" cy="27.5" r="1" fill="#6366F1"/>'),
    "icon_error_shield.svg": ("#ECFDF5", "#10B981", '<path d="M22 10 L32 14 V22 C32 28 27.5 32.5 22 35 C16.5 32.5 12 28 12 22 V14 Z" fill="none"/><polyline points="17.5,22.5 20.5,25.5 27,19" fill="none"/>'),
    "icon_commits.svg": ("#E8F0FE", "#1456F1", '<circle cx="22" cy="22" r="4.5" fill="none"/><line x1="9" y1="22" x2="17.5" y2="22"/><line x1="26.5" y1="22" x2="35" y2="22"/>'),
    "icon_inserted.svg": ("#ECFDF5", "#10B981", '<circle cx="22" cy="22" r="11" fill="none"/><line x1="22" y1="16" x2="22" y2="28"/><line x1="16" y1="22" x2="28" y2="22"/>'),
    "icon_updated.svg": ("#ECFEFF", "#06B6D4", '<path d="M31 19 A10 10 0 0 0 14 16" fill="none"/><polyline points="14,11 14,16 19,16" fill="none"/><path d="M13 25 A10 10 0 0 0 30 28" fill="none"/><polyline points="30,33 30,28 25,28" fill="none"/>'),
    "icon_written.svg": ("#EEF2FF", "#6366F1", '<path d="M22 29 V14" fill="none"/><polyline points="16,19 22,13 28,19" fill="none"/><path d="M12 27 V31 H32 V27" fill="none"/>'),
    "icon_timer.svg": ("#FEF3C7", "#D97706", '<circle cx="22" cy="23.5" r="9.5" fill="none"/><line x1="22" y1="23.5" x2="26.5" y2="19.5"/><line x1="18" y1="11" x2="26" y2="11"/>'),
    "icon_domains.svg": ("#E8F0FE", "#1456F1", '<circle cx="22" cy="13" r="3" fill="none"/><circle cx="13" cy="29" r="3" fill="none"/><circle cx="31" cy="29" r="3" fill="none"/><line x1="20.5" y1="15.8" x2="14.5" y2="26.2"/><line x1="23.5" y1="15.8" x2="29.5" y2="26.2"/><line x1="16" y1="29" x2="28" y2="29"/>'),
    "icon_glossary.svg": ("#ECFEFF", "#06B6D4", '<path d="M11 13 H20 C21.1 13 22 13.9 22 15 V31 C22 29.9 21.1 29 20 29 H11 Z" fill="none"/><path d="M33 13 H24 C22.9 13 22 13.9 22 15 V31 C22 29.9 22.9 29 24 29 H33 Z" fill="none"/>'),
    "icon_lineage.svg": ("#EEF2FF", "#6366F1", '<rect x="10" y="12" width="7" height="7" rx="2" fill="none"/><rect x="27" y="12" width="7" height="7" rx="2" fill="none"/><rect x="18.5" y="26" width="7" height="7" rx="2" fill="none"/><path d="M17 15.5 H27 M22 15.5 V26" fill="none"/>'),
    "icon_docs.svg": ("#ECFDF5", "#10B981", '<path d="M14 10 H25 L31 16 V34 H14 Z" fill="none"/><polyline points="18,24 21,27 27,20" fill="none"/>'),
    "icon_pii_lock.svg": ("#FEF3C7", "#D97706", '<rect x="13" y="20" width="18" height="13" rx="3" fill="none"/><path d="M17 20 V15 A5 5 0 0 1 27 15 V20" fill="none"/><circle cx="22" cy="26.5" r="1.5" fill="#D97706"/>'),
    "icon_stream_orders.svg": ("#E8F0FE", "#1456F1", '<polygon points="24,9 14,24 22,24 20,35 30,20 22,20" fill="none"/>'),
    "icon_stream_events.svg": ("#ECFEFF", "#0EA5E9", '<polyline points="9,24 15,24 18,15 22,31 26,18 29,24 35,24" fill="none"/>'),
    "icon_stream_gmv.svg": ("#ECFDF5", "#10B981", '<circle cx="22" cy="22" r="11" fill="none"/><path d="M22 14 V30 M26 17.5 C26 15.8 18 15.8 18 18.8 C18 21.8 26 21.5 26 24.8 C26 27.8 18 27.8 18 25.8" fill="none"/>'),
    "icon_stream_dq.svg": ("#ECFDF5", "#10B981", '<path d="M22 9 L32 13 V21 C32 27.5 27.5 32 22 35 C16.5 32 12 27.5 12 21 V13 Z" fill="none"/><polyline points="17,22 20.5,25.5 27.5,18.5" fill="none"/>'),
}


def build_card_icon_svg(bg_tint: str, stroke_color: str, inner_paths: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 44 44" width="44" height="44">
  <rect x="2" y="2" width="40" height="40" rx="12" fill="{bg_tint}" stroke="{stroke_color}" stroke-opacity="0.22" stroke-width="1.2"/>
  <g stroke="{stroke_color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
    {inner_paths}
  </g>
</svg>
"""


def make_svg_bookmark_button(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    svg_name: str,
    bookmark_name: str,
    hidden: bool = False,
) -> dict[str, Any]:
    single_visual: dict[str, Any] = {
        "visualType": "image",
        "drillFilterOtherVisuals": True,
        "objects": {
            "general": [{
                "properties": {
                    "imageUrl": {
                        "expr": {
                            "ResourcePackageItem": {
                                "PackageName": "RegisteredResources",
                                "PackageType": 1,
                                "ItemName": svg_name,
                            }
                        }
                    }
                }
            }],
            "imageScaling": [{"properties": {"imageScalingType": {"expr": {"Literal": {"Value": "'Fit'"}}}}}],
        },
        "vcObjects": {
            "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            "visualLink": [{
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "type": {"expr": {"Literal": {"Value": "'Bookmark'"}}},
                    "bookmark": {"expr": {"Literal": {"Value": f"'{bookmark_name}'"}}},
                }
            }],
        },
    }
    if hidden:
        single_visual["display"] = {"mode": "hidden"}
    cfg = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": single_visual,
    }
    return {
        "config": json.dumps(cfg, separators=(",", ":")),
        "filters": "[]",
        "height": float(h),
        "width": float(w),
        "x": float(x),
        "y": float(y),
        "z": float(z),
    }


def make_card_icon_badge(vid: str, card_x: int, card_y: int, card_w: int, svg_name: str) -> dict[str, Any]:
    ix = card_x + card_w - 46
    iy = card_y + 10
    cfg = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": ix, "y": iy, "z": 200, "width": 36, "height": 36, "tabOrder": 200}}],
        "singleVisual": {
            "visualType": "image",
            "drillFilterOtherVisuals": False,
            "objects": {
                "general": [{
                    "properties": {
                        "imageUrl": {
                            "expr": {
                                "ResourcePackageItem": {
                                    "PackageName": "RegisteredResources",
                                    "PackageType": 1,
                                    "ItemName": svg_name,
                                }
                            }
                        }
                    }
                }],
                "imageScaling": [{"properties": {"imageScalingType": {"expr": {"Literal": {"Value": "'Fit'"}}}}}],
            },
            "vcObjects": {
                "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
        },
    }
    return {
        "config": json.dumps(cfg, separators=(",", ":")),
        "filters": "[]",
        "height": 36.0,
        "width": 36.0,
        "x": float(ix),
        "y": float(iy),
        "z": 200.0,
    }


def make_drawer_bg_image(vid: str, x: int, y: int, w: int, h: int, z: int, svg_name: str) -> dict[str, Any]:
    cfg = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "image",
            "drillFilterOtherVisuals": True,
            "display": {"mode": "hidden"},
            "objects": {
                "general": [{
                    "properties": {
                        "imageUrl": {
                            "expr": {
                                "ResourcePackageItem": {
                                    "PackageName": "RegisteredResources",
                                    "PackageType": 1,
                                    "ItemName": svg_name,
                                }
                            }
                        }
                    }
                }],
                "imageScaling": [{"properties": {"imageScalingType": {"expr": {"Literal": {"Value": "'Fit'"}}}}}],
            },
            "vcObjects": {
                "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
                "dropShadow": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#020B26'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "55D"}}}}}],
            },
        },
    }
    return {
        "config": json.dumps(cfg, separators=(",", ":")),
        "filters": "[]",
        "height": float(h),
        "width": float(w),
        "x": float(x),
        "y": float(y),
        "z": float(z),
    }


def make_slicer(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    entity: str,
    col: str,
    title: str,
    hidden: bool = False,
) -> dict[str, Any]:
    qname = f"{entity}.{col}"
    sel = [{**field_col("t", col), "Name": qname}]
    objs = {
        "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
        "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }
    vc_objs = {
        "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "4D"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#38BDF8'"}}}}}, "radius": {"expr": {"Literal": {"Value": "10D"}}}}}],
        "title": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0B1F5C'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "10D"}}},
            }
        }],
    }
    return _vc_shell(
        vid, x, y, w, h, z, z, "slicer",
        {"Values": [{"queryRef": qname, "active": True}]},
        sel, [("t", entity)], title=title, objects=objs, vc_objects=vc_objs, hidden=hidden,
    )


def make_card(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    measure_name: str,
    label: str | None = None,
    accent_color: str = "#0B1F5C",
    font_size: str = "24D",
) -> dict[str, Any]:
    qname = f"_Metrics.{measure_name}"
    sel = [{**field_msr("m", measure_name), "Name": qname}]
    objs = {
        "labels": [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}, "fontSize": {"expr": {"Literal": {"Value": font_size}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{accent_color}'"}}}}}}}],
        "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }
    return _vc_shell(
        vid, x, y, w, h, z, z, "card",
        {"Values": [{"queryRef": qname}]},
        sel, [("m", "_Metrics")], title=label, objects=objs,
    )


def make_chart(
    vid: str,
    visual_type: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    title: str,
    cat_entity: str,
    cat_col: str,
    measures: list[str],
    show_value_axis: bool = False,
    show_data_labels: bool = True,
) -> dict[str, Any]:
    cat_q = f"{cat_entity}.{cat_col}"
    sel: list[dict[str, Any]] = [{**field_col("c", cat_col), "Name": cat_q}]
    y_proj = []
    for m in measures:
        mq = f"_Metrics.{m}"
        sel.append({**field_msr("m", m), "Name": mq})
        y_proj.append({"queryRef": mq})
    from_ents = [("c", cat_entity), ("m", "_Metrics")]

    val_axis_props: dict[str, Any] = {
        "show": {"expr": {"Literal": {"Value": "true" if show_value_axis else "false"}}},
        "showAxisTitle": {"expr": {"Literal": {"Value": "false"}}},
        "gridlineShow": {"expr": {"Literal": {"Value": "false"}}},
    }
    if show_value_axis:
        val_axis_props["labelColor"] = {"solid": {"color": {"expr": {"Literal": {"Value": "'#334E88'"}}}}}
        val_axis_props["fontSize"] = {"expr": {"Literal": {"Value": "9D"}}}

    chart_objects: dict[str, Any] = {
        # Keep category labels readable; hide X/Y axis titles and gridlines
        "categoryAxis": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "showAxisTitle": {"expr": {"Literal": {"Value": "false"}}},
                "gridlineShow": {"expr": {"Literal": {"Value": "false"}}},
                "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#334E88'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "9D"}}},
            }
        }],
        "valueAxis": [{"properties": val_axis_props}],
        "labels": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true" if show_data_labels else "false"}}},
                "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0B1F5C'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "10D"}}},
                "bold": {"expr": {"Literal": {"Value": "true"}}},
                "labelDisplayUnits": {"expr": {"Literal": {"Value": "0D"}}},
            }
        }],
        "legend": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true" if len(measures) > 1 else "false"}}},
                "showTitle": {"expr": {"Literal": {"Value": "false"}}},
                "position": {"expr": {"Literal": {"Value": "'Top'"}}},
                "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#334E88'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "9D"}}},
            }
        }],
    }
    if visual_type == "lineChart":
        chart_objects["lineStyles"] = [{
            "properties": {
                "strokeWidth": {"expr": {"Literal": {"Value": "3D"}}},
                "lineChartType": {"expr": {"Literal": {"Value": "'smooth'"}}},
                "showMarker": {"expr": {"Literal": {"Value": "true"}}},
                "markerSize": {"expr": {"Literal": {"Value": "5D"}}},
            }
        }]

    return _vc_shell(
        vid, x, y, w, h, z, z, visual_type,
        {"Category": [{"queryRef": cat_q, "active": True}], "Y": y_proj},
        sel, from_ents, title=title, objects=chart_objects,
    )


def make_table(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    title: str,
    cols: list[tuple[str, str]],
    measures: list[str] | None = None,
) -> dict[str, Any]:
    proj_vals: list[dict[str, Any]] = []
    sel: list[dict[str, Any]] = []
    entity_aliases: dict[str, str] = {}
    from_ents: list[tuple[str, str]] = []

    def get_alias(ent: str) -> str:
        if ent not in entity_aliases:
            alias = f"e{len(from_ents)}"
            entity_aliases[ent] = alias
            from_ents.append((alias, ent))
        return entity_aliases[ent]

    for entity, col in cols:
        qn = f"{entity}.{col}"
        proj_vals.append({"queryRef": qn})
        sel.append({**field_col(get_alias(entity), col), "Name": qn})
    for m in (measures or []):
        mq = f"_Metrics.{m}"
        proj_vals.append({"queryRef": mq})
        sel.append({**field_msr(get_alias("_Metrics"), m), "Name": mq})
    return _vc_shell(
        vid, x, y, w, h, z, z, "tableEx",
        {"Values": proj_vals},
        sel, from_ents, title=title,
    )


PAGE_SVGS: list[tuple[str, str, str, str]] = [
    (
        "olist_bg_p1.svg",
        "Data Engineering Health & Medallion Overview",
        "Live observability across Bronze, Bronze Stream, Silver, Quarantine, Gold, Gov & Ops",
        "LIVE OBSERVABILITY",
    ),
    (
        "olist_bg_p2.svg",
        "Lakehouse Inventory, Schema & ADLS Bronze Monitor",
        "Per-object row & column counts, Freshness SLA, Spark data types, and 11 Bronze ADLS folders",
        "INVENTORY & SCHEMA",
    ),
    (
        "olist_bg_p3.svg",
        "Delta Transaction Tracing & Pipeline Audit Logs",
        "DESCRIBE HISTORY commits (MERGE INTO, WRITE, STREAMING), row deltas, and collector runs",
        "DELTA TRACE AUDIT",
    ),
    (
        "olist_bg_p4.svg",
        "Multi-Domain Governance, OneLake Security & Glossary",
        "Business Domains, OneLake Security Read Roles, Data Owners, PII Candidates & 25 Approved KPIs",
        "GOVERNANCE & PII",
    ),
    (
        "olist_bg_p5.svg",
        "Live Streaming Monitor & Real-Time Chaos Quarantine",
        "Fabric Eventstream throughput, live order lifecycle states, revenue by payment & DQ quarantine isolation",
        "LIVE STREAMING",
    ),
]


def _page_bg_config(svg_filename: str) -> str:
    cfg = {
        "objects": {
            "background": [
                {
                    "properties": {
                        "image": {
                            "image": {
                                "name": {"expr": {"Literal": {"Value": f"'{svg_filename}'"}}},
                                "url": {
                                    "expr": {
                                        "ResourcePackageItem": {
                                            "PackageName": "RegisteredResources",
                                            "PackageType": 1,
                                            "ItemName": svg_filename,
                                        }
                                    }
                                },
                                "scaling": {"expr": {"Literal": {"Value": "'Fit'"}}},
                            }
                        },
                        "transparency": {"expr": {"Literal": {"Value": "0D"}}},
                    }
                }
            ]
        }
    }
    return json.dumps(cfg, separators=(",", ":"))


FILTER_DRAWER_SVG = "olist_filter_drawer.svg"
LANDING_BG_SVG = "olist_bg_landing.svg"
NAV_BACK_SVG = "olist_nav_back.svg"
NAV_HOME_SVG = "olist_nav_home.svg"

# (page_key, display_name, nav_label, nav_x, nav_w, portal_svg, badge, desc1, desc2, meta_tag, accent, tint, icon_paths)
DASHBOARD_NAV_SPECS: list[tuple[str, str, str, int, int, str, str, str, str, str, str, str, str]] = [
    (
        "p1",
        "Executive Health & Layers",
        "Executive Health",
        242,
        186,
        "olist_portal_p1.svg",
        "DASHBOARD 01",
        "Platform health score, financial",
        "parity, SCD2 & layer breakdown.",
        "9 KPIs · 3 Charts · Layer Table",
        "#1456F1",
        "#E8F0FE",
        '<path d="M22 8 L33 12 V21 C33 28 28 33 22 36 C16 33 11 28 11 21 V12 Z" fill="none"/><polyline points="15,22 19,22 21,17 24,26 26,22 29,22" fill="none"/>',
    ),
    (
        "p2",
        "Inventory, Schema & Bronze",
        "Inventory & Bronze",
        440,
        196,
        "olist_portal_p2.svg",
        "DASHBOARD 02",
        "Lakehouse tables, Freshness SLA,",
        "ADLS Bronze & Spark types.",
        "4 KPIs · 2 Tables · Schema Chart",
        "#0EA5E9",
        "#ECFEFF",
        '<polygon points="22,10 33,16 33,28 22,34 11,28 11,16" fill="none"/><polyline points="11,16 22,22 33,16" fill="none"/><line x1="22" y1="22" x2="22" y2="34"/>',
    ),
    (
        "p3",
        "Delta Tracing & Logs",
        "Delta Tracing",
        648,
        164,
        "olist_portal_p3.svg",
        "DASHBOARD 03",
        "Delta DESCRIBE HISTORY commits,",
        "MERGE deltas, MB & audit runs.",
        "5 KPIs · 2 Charts · 2 Audit Logs",
        "#10B981",
        "#ECFDF5",
        '<circle cx="22" cy="22" r="4.5" fill="none"/><line x1="9" y1="22" x2="17.5" y2="22"/><line x1="26.5" y1="22" x2="35" y2="22"/>',
    ),
    (
        "p4",
        "Governance & Glossary",
        "Governance & KPIs",
        824,
        192,
        "olist_portal_p4.svg",
        "DASHBOARD 04",
        "OneLake security, PII guard,",
        "25 bilingual KPIs & lineage.",
        "5 KPIs · 3 Governance Tables",
        "#6366F1",
        "#EEF2FF",
        '<circle cx="22" cy="13" r="3" fill="none"/><circle cx="13" cy="29" r="3" fill="none"/><circle cx="31" cy="29" r="3" fill="none"/><line x1="20.5" y1="15.8" x2="14.5" y2="26.2"/><line x1="23.5" y1="15.8" x2="29.5" y2="26.2"/><line x1="16" y1="29" x2="28" y2="29"/>',
    ),
    (
        "p5",
        "Live Streaming Monitor",
        "Live Streaming",
        1028,
        178,
        "olist_portal_p5.svg",
        "DASHBOARD 05",
        "Eventstream live orders, real-time",
        "revenue & chaos DQ quarantine.",
        "5 KPIs · 2 Charts · 2 Live Tables",
        "#0891B2",
        "#ECFEFF",
        '<polygon points="24,9 14,24 22,24 20,35 30,20 22,20" fill="none"/>',
    ),
]


def _make_nav_bar_visuals(
    current_pkey: str,
    landing_id: str,
    page_ids: dict[str, str],
) -> list[dict[str, Any]]:
    """Build Back, Home, and 4 active/idle PageNavigation pills in the y=74..122 nav bar."""
    navs: list[dict[str, Any]] = [
        make_svg_nav_button(
            det_hex(f"{current_pkey}_nav_back"), 28, 81, 92, 34, 101,
            NAV_BACK_SVG, "Back",
        ),
        make_svg_nav_button(
            det_hex(f"{current_pkey}_nav_home"), 130, 81, 98, 34, 102,
            NAV_HOME_SVG, "PageNavigation", target_page_id=landing_id,
        ),
    ]
    for idx, (tab_key, _, _, nav_x, nav_w, *_rest) in enumerate(DASHBOARD_NAV_SPECS):
        state = "active" if tab_key == current_pkey else "idle"
        svg_name = f"olist_nav_{tab_key}_{state}.svg"
        navs.append(
            make_svg_nav_button(
                det_hex(f"{current_pkey}_nav_{tab_key}"),
                nav_x, 81, nav_w, 34, 103 + idx,
                svg_name, "PageNavigation", target_page_id=page_ids[tab_key],
            )
        )
    return navs


def _make_filter_drawer(
    page_key: str,
    page_id: str,
    page_label: str,
    slicer_specs: list[tuple[str, str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build top-right Filters button, hidden Olist gradient drawer + slicers + Close button, and 2 bookmarks."""
    show_bm = f"Bookmark_{page_key}_show"
    hide_bm = f"Bookmark_{page_key}_hide"

    open_btn_id = det_hex(f"{page_key}_open_filters")
    drawer_bg_id = det_hex(f"{page_key}_drawer_bg")
    close_btn_id = det_hex(f"{page_key}_close_filters")

    open_btn = make_svg_bookmark_button(
        open_btn_id, 1408, 17, 164, 40, 100,
        FILTER_BTN_SVG, show_bm, hidden=False,
    )
    drawer_bg = make_drawer_bg_image(drawer_bg_id, 1188, 128, 388, 754, 500, FILTER_DRAWER_SVG)
    close_btn = make_svg_bookmark_button(
        close_btn_id, 1452, 144, 104, 36, 520,
        CLOSE_BTN_SVG, hide_bm, hidden=True,
    )

    drawer_visuals: list[dict[str, Any]] = [open_btn, drawer_bg, close_btn]
    target_ids: list[str] = [drawer_bg_id, close_btn_id]

    for idx, (entity, col, title) in enumerate(slicer_specs):
        sid = det_hex(f"{page_key}_s{idx + 1}")
        sy = 216 + idx * 100
        drawer_visuals.append(
            make_slicer(sid, 1212, sy, 340, 82, 510 + idx, entity, col, title, hidden=True)
        )
        target_ids.append(sid)

    def _bm(name: str, display: str, mode: str) -> dict[str, Any]:
        return {
            "displayName": display,
            "name": name,
            "explorationState": {
                "version": "1.3",
                "activeSection": page_id,
                "sections": {
                    page_id: {
                        "visualContainers": {
                            tid: {"singleVisual": {"display": {"mode": mode}}}
                            for tid in target_ids
                        }
                    }
                },
            },
            "options": {
                "targetVisualNames": target_ids,
                "suppressData": True,
                "suppressActiveSection": True,
            },
        }

    bookmarks = [
        _bm(show_bm, f"{page_label} - Show Filters", "visible"),
        _bm(hide_bm, f"{page_label} - Hide Filters", "hidden"),
    ]
    return drawer_visuals, bookmarks


def build_pages() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    # Pre-compute deterministic page IDs for PageNavigation buttons
    landing_name = "Platform Overview"
    landing_id = det_hex(f"page::{landing_name}")
    page_ids = {pkey: det_hex(f"page::{dname}") for pkey, dname, *_ in DASHBOARD_NAV_SPECS}

    # --------------------------------------------------------------------------
    # PAGE 0 (Landing): Platform Overview (Animated Olist Flow + 4 KPIs + 4 Portal Cards)
    # --------------------------------------------------------------------------
    landing_visuals = [
        make_card(det_hex("land_k1"), 28, 452, 371, 110, 1, "Platform Health Score", "Platform Health (0-100)", accent_color="#1456F1", font_size="28D"),
        make_card_icon_badge(det_hex("land_k1_ico"), 28, 452, 371, "icon_health.svg"),
        make_card(det_hex("land_k2"), 419, 452, 371, 110, 2, "Total Tables (Latest)", "Lakehouse Delta Tables", font_size="28D"),
        make_card_icon_badge(det_hex("land_k2_ico"), 419, 452, 371, "icon_tables.svg"),
        make_card(det_hex("land_k3"), 810, 452, 371, 110, 3, "Total Rows (Latest)", "Governed Lakehouse Rows", font_size="26D"),
        make_card_icon_badge(det_hex("land_k3_ico"), 810, 452, 371, "icon_rows.svg"),
        make_card(det_hex("land_k4"), 1201, 452, 371, 110, 4, "Approved Glossary KPIs", "Approved Glossary KPIs", accent_color="#10B981", font_size="28D"),
        make_card_icon_badge(det_hex("land_k4_ico"), 1201, 452, 371, "icon_glossary.svg"),
    ]
    for idx, (pkey, _dname, _nlbl, _nx, _nw, portal_svg, *_rest) in enumerate(DASHBOARD_NAV_SPECS):
        px = 28 + idx * 312
        landing_visuals.append(
            make_svg_nav_button(
                det_hex(f"land_portal_{pkey}"), px, 588, 296, 276, 10 + idx,
                portal_svg, "PageNavigation", target_page_id=page_ids[pkey],
            )
        )

    # --------------------------------------------------------------------------
    # PAGE 1: Executive Health & Layers (Content y=136..878 below y=74..122 nav bar)
    # --------------------------------------------------------------------------
    p1_main = [
        # Left Hero Spotlight Column (x=28..356, w=328)
        make_card(det_hex("p1_c1"), 28, 136, 328, 168, 1, "Platform Health Score", "Health Score (0-100)", accent_color="#1456F1", font_size="38D"),
        make_card_icon_badge(det_hex("p1_c1_ico"), 28, 136, 328, "icon_health.svg"),
        make_card(det_hex("p1_q1"), 28, 320, 328, 100, 2, "Latest Financial Parity", "Financial Parity", accent_color="#10B981", font_size="20D"),
        make_card_icon_badge(det_hex("p1_q1_ico"), 28, 320, 328, "icon_parity.svg"),
        make_card(det_hex("p1_q2"), 28, 436, 328, 100, 3, "Latest SCD2 Integrity", "SCD2 Integrity", accent_color="#10B981", font_size="20D"),
        make_card_icon_badge(det_hex("p1_q2_ico"), 28, 436, 328, "icon_scd2.svg"),
        make_card(det_hex("p1_q3"), 28, 552, 328, 96, 4, "Total Quarantine Rows", "Quarantine Rows", accent_color="#D97706", font_size="22D"),
        make_card_icon_badge(det_hex("p1_q3_ico"), 28, 552, 328, "icon_quarantine.svg"),
        make_chart(
            det_hex("p1_ch3"), "lineChart", 28, 664, 328, 214, 5,
            "Health Score Trend",
            "ops_fact_pipeline_run_audit", "run_started_at", ["Platform Health Score"],
            show_value_axis=True, show_data_labels=False,
        ),
        # Right Executive Stage (x=376..1572, w=1196)
        make_card(det_hex("p1_c2"), 376, 136, 224, 106, 6, "Total Tables (Latest)", "Delta Tables", font_size="26D"),
        make_card_icon_badge(det_hex("p1_c2_ico"), 376, 136, 224, "icon_tables.svg"),
        make_card(det_hex("p1_c3"), 619, 136, 224, 106, 7, "Total Views (Latest)", "Analytical Views", font_size="26D"),
        make_card_icon_badge(det_hex("p1_c3_ico"), 619, 136, 224, "icon_views.svg"),
        make_card(det_hex("p1_c4"), 862, 136, 224, 106, 8, "Total Rows (Latest)", "Total Rows", font_size="24D"),
        make_card_icon_badge(det_hex("p1_c4_ico"), 862, 136, 224, "icon_rows.svg"),
        make_card(det_hex("p1_c5"), 1105, 136, 224, 106, 9, "Total Columns (Latest)", "Total Columns", font_size="26D"),
        make_card_icon_badge(det_hex("p1_c5_ico"), 1105, 136, 224, "icon_columns.svg"),
        make_card(det_hex("p1_c6"), 1348, 136, 224, 106, 10, "Total Storage (MB)", "Storage (MB)", font_size="24D"),
        make_card_icon_badge(det_hex("p1_c6_ico"), 1348, 136, 224, "icon_storage.svg"),
        make_chart(
            det_hex("p1_ch1"), "clusteredBarChart", 376, 260, 588, 296, 11,
            "Total Rows by Medallion Layer (Latest Snapshot)",
            "ops_fact_table_inventory_snapshot", "medallion_layer", ["Total Rows (Latest)"],
        ),
        make_chart(
            det_hex("p1_ch2"), "clusteredColumnChart", 984, 260, 588, 296, 12,
            "Tables vs Views Count by Medallion Layer",
            "ops_fact_table_inventory_snapshot", "medallion_layer", ["Total Tables (Latest)", "Total Views (Latest)"],
        ),
        make_table(
            det_hex("p1_tbl1"), 376, 574, 1196, 304, 13,
            "Medallion Layer Breakdown (Latest Snapshot)",
            [("ops_fact_table_inventory_snapshot", "medallion_layer")],
            ["Total Tables (Latest)", "Total Views (Latest)", "Total Rows (Latest)", "Total Columns (Latest)", "Total Storage (MB)"],
        ),
    ]
    p1_slicers = [
        ("ops_fact_table_inventory_snapshot", "medallion_layer", "Medallion Layer"),
        ("gov_dim_business_domain", "domain_name", "Business Domain"),
        ("ops_fact_table_inventory_snapshot", "freshness_sla_status", "Freshness SLA"),
    ]

    # --------------------------------------------------------------------------
    # PAGE 2: Inventory, Schema & Bronze
    # --------------------------------------------------------------------------
    p2_main = [
        make_card(det_hex("p2_c1"), 28, 136, 371, 106, 1, "Total Objects (Latest)", "Tables + Views", accent_color="#1456F1", font_size="28D"),
        make_card_icon_badge(det_hex("p2_c1_ico"), 28, 136, 371, "icon_objects.svg"),
        make_card(det_hex("p2_c2"), 419, 136, 371, 106, 2, "Bronze Total Files", "ADLS Bronze Files", font_size="28D"),
        make_card_icon_badge(det_hex("p2_c2_ico"), 419, 136, 371, "icon_files.svg"),
        make_card(det_hex("p2_c3"), 810, 136, 371, 106, 3, "Bronze Total Size (MB)", "ADLS Bronze Size (MB)", font_size="28D"),
        make_card_icon_badge(det_hex("p2_c3_ico"), 810, 136, 371, "icon_cloud_size.svg"),
        make_card(det_hex("p2_c4"), 1201, 136, 371, 106, 4, "Error Objects Count", "Failed Inspections", accent_color="#10B981", font_size="28D"),
        make_card_icon_badge(det_hex("p2_c4_ico"), 1201, 136, 371, "icon_error_shield.svg"),
        make_table(
            det_hex("p2_tbl1"), 28, 260, 1544, 306, 5,
            "Lakehouse Object Inventory (Tables & Views)",
            [
                ("ops_fact_table_inventory_snapshot", "full_name"),
                ("ops_fact_table_inventory_snapshot", "medallion_layer"),
                ("ops_fact_table_inventory_snapshot", "object_type"),
                ("ops_fact_table_inventory_snapshot", "freshness_sla_status"),
            ],
            ["Total Rows (Latest)", "Total Columns (Latest)", "Total Delta Files (Latest)", "Total Storage (MB)"],
        ),
        make_table(
            det_hex("p2_tbl2"), 28, 584, 910, 294, 6,
            "Bronze ADLS Gen2 / OneLake Shortcut Folder Monitor (11 Sources)",
            [
                ("ops_fact_bronze_file_inventory", "bronze_domain"),
                ("ops_fact_bronze_file_inventory", "entity_name"),
                ("ops_fact_bronze_file_inventory", "file_format"),
                ("ops_fact_bronze_file_inventory", "folder_status"),
            ],
            ["Bronze Total Files", "Bronze Total Size (MB)"],
        ),
        make_chart(
            det_hex("p2_ch1"), "clusteredBarChart", 958, 584, 614, 294, 7,
            "Column Schema Distribution by Spark Data Type",
            "ops_fact_column_schema_snapshot", "data_type", ["Schema Columns (Latest)"],
        ),
    ]
    p2_slicers = [
        ("ops_fact_table_inventory_snapshot", "medallion_layer", "Medallion Layer"),
        ("ops_fact_table_inventory_snapshot", "object_type", "Object Type"),
        ("ops_fact_table_inventory_snapshot", "freshness_sla_status", "Freshness SLA"),
        ("ops_fact_table_inventory_snapshot", "schema_name", "Schema Name"),
    ]

    # --------------------------------------------------------------------------
    # PAGE 3: Delta Tracing & Logs
    # --------------------------------------------------------------------------
    p3_main = [
        make_card(det_hex("p3_c1"), 28, 136, 292, 106, 1, "Total Delta Commits", "Delta Commits", accent_color="#1456F1", font_size="28D"),
        make_card_icon_badge(det_hex("p3_c1_ico"), 28, 136, 292, "icon_commits.svg"),
        make_card(det_hex("p3_c2"), 341, 136, 292, 106, 2, "Total Rows Inserted", "Rows Inserted", font_size="26D"),
        make_card_icon_badge(det_hex("p3_c2_ico"), 341, 136, 292, "icon_inserted.svg"),
        make_card(det_hex("p3_c3"), 654, 136, 292, 106, 3, "Total Rows Updated", "Rows Updated", font_size="26D"),
        make_card_icon_badge(det_hex("p3_c3_ico"), 654, 136, 292, "icon_updated.svg"),
        make_card(det_hex("p3_c4"), 967, 136, 292, 106, 4, "Total Data Written (MB)", "Data Written (MB)", font_size="26D"),
        make_card_icon_badge(det_hex("p3_c4_ico"), 967, 136, 292, "icon_written.svg"),
        make_card(det_hex("p3_c5"), 1280, 136, 292, 106, 5, "Latest Run Duration (sec)", "Audit Duration (sec)", font_size="26D"),
        make_card_icon_badge(det_hex("p3_c5_ico"), 1280, 136, 292, "icon_timer.svg"),
        make_chart(
            det_hex("p3_ch1"), "clusteredBarChart", 28, 260, 762, 244, 6,
            "Delta Commits by Operation Type",
            "ops_fact_delta_operation_trace", "operation", ["Total Delta Commits"],
        ),
        make_chart(
            det_hex("p3_ch2"), "clusteredBarChart", 810, 260, 762, 244, 7,
            "Rows Inserted vs Updated by Table",
            "ops_fact_delta_operation_trace", "full_name", ["Total Rows Inserted", "Total Rows Updated"],
        ),
        make_table(
            det_hex("p3_tbl1"), 28, 522, 860, 356, 8,
            "Delta Commit Operation Trace Log",
            [
                ("ops_fact_delta_operation_trace", "commit_ts"),
                ("ops_fact_delta_operation_trace", "full_name"),
                ("ops_fact_delta_operation_trace", "delta_version"),
                ("ops_fact_delta_operation_trace", "operation"),
            ],
            ["Total Rows Inserted", "Total Rows Updated", "Total Data Written (MB)"],
        ),
        make_table(
            det_hex("p3_tbl2"), 908, 522, 664, 356, 9,
            "Pipeline Collector Run Audit History",
            [
                ("ops_fact_pipeline_run_audit", "run_started_at"),
                ("ops_fact_pipeline_run_audit", "status"),
                ("ops_fact_pipeline_run_audit", "platform_health_score"),
                ("ops_fact_pipeline_run_audit", "financial_parity_passed"),
                ("ops_fact_pipeline_run_audit", "scd2_integrity_passed"),
            ],
            None,
        ),
    ]
    p3_slicers = [
        ("ops_fact_delta_operation_trace", "medallion_layer", "Medallion Layer"),
        ("ops_fact_delta_operation_trace", "operation", "Delta Operation"),
        ("ops_fact_delta_operation_trace", "full_name", "Table Full Name"),
    ]

    # --------------------------------------------------------------------------
    # PAGE 4: Governance & Glossary
    # --------------------------------------------------------------------------
    p4_main = [
        make_card(det_hex("p4_c1"), 28, 136, 292, 106, 1, "Business Domains Count", "Business Domains", accent_color="#1456F1", font_size="28D"),
        make_card_icon_badge(det_hex("p4_c1_ico"), 28, 136, 292, "icon_domains.svg"),
        make_card(det_hex("p4_c2"), 341, 136, 292, 106, 2, "Approved Glossary KPIs", "Glossary KPIs", font_size="28D"),
        make_card_icon_badge(det_hex("p4_c2_ico"), 341, 136, 292, "icon_glossary.svg"),
        make_card(det_hex("p4_c3"), 654, 136, 292, 106, 3, "Glossary Lineage Links", "Lineage Links", font_size="28D"),
        make_card_icon_badge(det_hex("p4_c3_ico"), 654, 136, 292, "icon_lineage.svg"),
        make_card(det_hex("p4_c4"), 967, 136, 292, 106, 4, "Documentation Coverage %", "Documentation %", accent_color="#10B981", font_size="28D"),
        make_card_icon_badge(det_hex("p4_c4_ico"), 967, 136, 292, "icon_docs.svg"),
        make_card(det_hex("p4_c5"), 1280, 136, 292, 106, 5, "PII Candidate Columns", "PII Candidates", accent_color="#D97706", font_size="28D"),
        make_card_icon_badge(det_hex("p4_c5_ico"), 1280, 136, 292, "icon_pii_lock.svg"),
        make_table(
            det_hex("p4_tbl1"), 28, 260, 1544, 214, 6,
            "Multi-Domain Ownership, OneLake Security & Governance Coverage",
            [
                ("gov_dim_business_domain", "domain_name"),
                ("gov_dim_business_domain", "onelake_security_role"),
                ("gov_dim_business_domain", "data_owner"),
                ("gov_dim_business_domain", "data_steward"),
            ],
            ["Governed Assets Count", "Approved Glossary KPIs", "PII Candidate Columns", "Cataloged Columns Count"],
        ),
        make_table(
            det_hex("p4_tbl2"), 28, 492, 860, 386, 7,
            "Official Bilingual Business Glossary (25 Terms & KPIs)",
            [
                ("gov_dim_business_glossary", "term_id"),
                ("gov_dim_business_glossary", "term_name"),
                ("gov_dim_business_glossary", "term_name_ar"),
                ("gov_dim_business_glossary", "category"),
                ("gov_dim_business_glossary", "canonical_table"),
            ],
            None,
        ),
        make_table(
            det_hex("p4_tbl3"), 908, 492, 664, 386, 8,
            "KPI-to-Column Lineage & Impact Analysis",
            [
                ("gov_bridge_glossary_column_lineage", "term_id"),
                ("gov_bridge_glossary_column_lineage", "full_table_name"),
                ("gov_bridge_glossary_column_lineage", "column_name"),
                ("gov_bridge_glossary_column_lineage", "lineage_role"),
            ],
            None,
        ),
    ]
    p4_slicers = [
        ("gov_dim_business_domain", "domain_name", "Business Domain"),
        ("gov_dim_business_domain", "onelake_security_role", "OneLake Security Role"),
        ("gov_dim_data_asset", "pii_classification", "PII Classification"),
        ("gov_dim_business_glossary", "category", "Glossary Category"),
    ]

    # --------------------------------------------------------------------------
    # PAGE 5: Live Streaming Monitor (Eventstream + gold.fact_live_orders + DQ)
    # --------------------------------------------------------------------------
    p5_main = [
        make_card(det_hex("p5_c1"), 28, 136, 296, 110, 1, "Live Orders Count", "Live Orders (Gold)", accent_color="#1456F1", font_size="28D"),
        make_card_icon_badge(det_hex("p5_c1_ico"), 28, 136, 296, "icon_stream_orders.svg"),
        make_card(det_hex("p5_c2"), 340, 136, 296, 110, 2, "Live Events Processed", "Valid Stream Events", accent_color="#0EA5E9", font_size="28D"),
        make_card_icon_badge(det_hex("p5_c2_ico"), 340, 136, 296, "icon_stream_events.svg"),
        make_card(det_hex("p5_c3"), 652, 136, 296, 110, 3, "Live Gross Revenue (BRL)", "Live Revenue (BRL)", accent_color="#10B981", font_size="26D"),
        make_card_icon_badge(det_hex("p5_c3_ico"), 652, 136, 296, "icon_stream_gmv.svg"),
        make_card(det_hex("p5_c4"), 964, 136, 296, 110, 4, "Stream DQ Pass Rate %", "Stream DQ Pass Rate", accent_color="#10B981", font_size="28D"),
        make_card_icon_badge(det_hex("p5_c4_ico"), 964, 136, 296, "icon_stream_dq.svg"),
        make_card(det_hex("p5_c5"), 1276, 136, 296, 110, 5, "Stream Quarantined Events", "Quarantined Chaos", accent_color="#D97706", font_size="28D"),
        make_card_icon_badge(det_hex("p5_c5_ico"), 1276, 136, 296, "icon_quarantine.svg"),
        make_chart(
            det_hex("p5_ch1"), "clusteredBarChart", 28, 266, 762, 274, 6,
            "Live Orders by Customer State",
            "gold_fact_live_orders", "customer_state", ["Live Orders Count"],
        ),
        make_chart(
            det_hex("p5_ch2"), "clusteredColumnChart", 810, 266, 762, 274, 7,
            "Live Revenue (BRL) by Payment Type",
            "gold_fact_live_orders", "payment_type", ["Live Gross Revenue (BRL)"],
        ),
        make_table(
            det_hex("p5_tbl1"), 28, 560, 960, 318, 8,
            "Recent Live Orders (gold.fact_live_orders)",
            [
                ("gold_fact_live_orders", "order_id"),
                ("gold_fact_live_orders", "sim_tag"),
                ("gold_fact_live_orders", "current_event_status"),
                ("gold_fact_live_orders", "customer_state"),
                ("gold_fact_live_orders", "product_category_name_english"),
                ("gold_fact_live_orders", "payment_type"),
                ("gold_fact_live_orders", "total_amount"),
                ("gold_fact_live_orders", "last_event_utc"),
            ],
            None,
        ),
        make_table(
            det_hex("p5_tbl2"), 1008, 560, 564, 318, 9,
            "Quarantined Stream Events (Chaos DQ)",
            [
                ("silver_quarantine_order_lifecycle_events", "dq_rejection_reason"),
                ("silver_quarantine_order_lifecycle_events", "event_type"),
                ("silver_quarantine_order_lifecycle_events", "order_id"),
                ("silver_quarantine_order_lifecycle_events", "unit_price"),
                ("silver_quarantine_order_lifecycle_events", "quarantined_at"),
            ],
            None,
        ),
    ]
    p5_slicers = [
        ("gold_fact_live_orders", "current_event_status", "Order Lifecycle State"),
        ("gold_fact_live_orders", "customer_state", "Customer State"),
        ("gold_fact_live_orders", "payment_type", "Payment Type"),
        ("gold_fact_live_orders", "product_category_name_english", "Product Category"),
    ]

    sections: list[dict[str, Any]] = [
        {
            "config": _page_bg_config(LANDING_BG_SVG),
            "displayName": landing_name,
            "displayOption": 1,
            "filters": "[]",
            "height": float(PAGE_HEIGHT),
            "name": landing_id,
            "ordinal": 0,
            "visualContainers": landing_visuals,
            "width": float(PAGE_WIDTH),
        }
    ]

    dash_pages = [
        ("p1", "Executive Health & Layers", PAGE_SVGS[0][0], p1_main, p1_slicers),
        ("p2", "Inventory, Schema & Bronze", PAGE_SVGS[1][0], p2_main, p2_slicers),
        ("p3", "Delta Tracing & Logs", PAGE_SVGS[2][0], p3_main, p3_slicers),
        ("p4", "Governance & Glossary", PAGE_SVGS[3][0], p4_main, p4_slicers),
        ("p5", "Live Streaming Monitor", PAGE_SVGS[4][0], p5_main, p5_slicers),
    ]

    all_bookmarks: list[dict[str, Any]] = []
    for idx, (pkey, display_name, svg_file, main_visuals, slicer_specs) in enumerate(dash_pages, start=1):
        page_id = page_ids[pkey]
        nav_visuals = _make_nav_bar_visuals(pkey, landing_id, page_ids)
        drawer_visuals, page_bookmarks = _make_filter_drawer(pkey, page_id, display_name, slicer_specs)
        all_bookmarks.extend(page_bookmarks)
        sections.append({
            "config": _page_bg_config(svg_file),
            "displayName": display_name,
            "displayOption": 1,
            "filters": "[]",
            "height": float(PAGE_HEIGHT),
            "name": page_id,
            "ordinal": idx,
            "visualContainers": main_visuals + nav_visuals + drawer_visuals,
            "width": float(PAGE_WIDTH),
        })
    return sections, all_bookmarks


def build_theme() -> dict[str, Any]:
    clean_chart_style = {
        "categoryAxis": [{"show": True, "showAxisTitle": False, "gridlineShow": False, "labelColor": {"solid": {"color": "#334E88"}}, "fontSize": 9}],
        "valueAxis": [{"show": False, "showAxisTitle": False, "gridlineShow": False}],
        "labels": [{"show": True, "color": {"solid": {"color": "#0B1F5C"}}, "fontSize": 10, "bold": True}],
    }
    return {
        "name": "RetailObservabilityTheme",
        "dataColors": [
            "#1456F1",
            "#0EA5E9",
            "#10B981",
            "#6366F1",
            "#F59E0B",
            "#EF4444",
            "#0284C7",
            "#334E88",
        ],
        "background": "#EEF3FB",
        "foreground": "#0B1F5C",
        "tableAccent": "#1456F1",
        "good": "#10B981",
        "neutral": "#F59E0B",
        "bad": "#EF4444",
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": "#D6E2F6"}}, "radius": 12}],
                    "dropShadow": [{"show": True, "color": {"solid": {"color": "#020B26"}}, "preset": "BottomRight", "transparency": 91}],
                    "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 11, "fontColor": {"solid": {"color": "#0B1F5C"}}}],
                }
            },
            "clusteredBarChart": {"*": clean_chart_style},
            "clusteredColumnChart": {"*": clean_chart_style},
            "lineChart": {"*": clean_chart_style},
            "tableEx": {
                "*": {
                    "grid": [{"gridVertical": False, "gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": "#E8EFFA"}}, "textSize": 10}],
                    "columnHeaders": [{"fontColor": {"solid": {"color": "#0B1F5C"}}, "backColor": {"solid": {"color": "#EDF3FD"}}, "fontFamily": "Segoe UI Semibold", "fontSize": 10}],
                    "values": [{"fontColorPrimary": {"solid": {"color": "#1E293B"}}, "backColorPrimary": {"solid": {"color": "#FFFFFF"}}, "fontColorSecondary": {"solid": {"color": "#1E293B"}}, "backColorSecondary": {"solid": {"color": "#F8FAFE"}}}],
                }
            },
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#EEF3FB"}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": "#E2EAF7"}}, "transparency": 0}],
                }
            },
        },
    }


def build_report_json() -> dict[str, Any]:
    sections, bookmarks = build_pages()
    report_config = {
        "version": "5.55",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU06", "version": "5.55", "type": 2},
            "customTheme": {"name": "RetailObservabilityTheme", "version": "5.55", "type": 1},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "bookmarks": bookmarks,
        "slowDataSourceSettings": {
            "isCrossHighlightingDisabled": False,
            "isSlicerSelectionsButtonEnabled": False,
            "isFilterSelectionsButtonEnabled": False,
            "isFieldWellButtonEnabled": False,
            "isApplyAllButtonEnabled": False,
        },
        "linguisticSchemaSyncVersion": 2,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "exportDataMode": 1,
            "defaultFilterPaneHidden": True,
        },
    }
    registered_items = [
        {"name": "RetailObservabilityTheme", "path": "RetailObservabilityTheme.json", "type": 201},
        {"name": LANDING_BG_SVG, "path": LANDING_BG_SVG, "type": 100},
        {"name": NAV_BACK_SVG, "path": NAV_BACK_SVG, "type": 100},
        {"name": NAV_HOME_SVG, "path": NAV_HOME_SVG, "type": 100},
        {"name": FILTER_DRAWER_SVG, "path": FILTER_DRAWER_SVG, "type": 100},
        {"name": FILTER_BTN_SVG, "path": FILTER_BTN_SVG, "type": 100},
        {"name": CLOSE_BTN_SVG, "path": CLOSE_BTN_SVG, "type": 100},
    ]
    for pkey, _dname, _nlbl, _nx, _nw, portal_svg, *_rest in DASHBOARD_NAV_SPECS:
        registered_items.append({"name": portal_svg, "path": portal_svg, "type": 100})
        registered_items.append({"name": f"olist_nav_{pkey}_active.svg", "path": f"olist_nav_{pkey}_active.svg", "type": 100})
        registered_items.append({"name": f"olist_nav_{pkey}_idle.svg", "path": f"olist_nav_{pkey}_idle.svg", "type": 100})
    for svg_file, _, _, _ in PAGE_SVGS:
        registered_items.append({"name": svg_file, "path": svg_file, "type": 100})
    for icon_file in CARD_ICON_SPECS:
        registered_items.append({"name": icon_file, "path": icon_file, "type": 100})
    return {
        "config": json.dumps(report_config, separators=(",", ":")),
        "layoutOptimization": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": [
                        {
                            "name": "CY24SU06",
                            "path": "BaseThemes/CY24SU06.json",
                            "type": 202,
                        }
                    ],
                    "name": "SharedResources",
                    "type": 2,
                }
            },
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": registered_items,
                    "name": "RegisteredResources",
                    "type": 1,
                }
            },
        ],
        "sections": sections,
    }


# ==============================================================================
# 5. PROJECT WRITER ENTRYPOINT
# ==============================================================================
def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


def generate_project(out_dir: Path, server: str, database: str) -> None:
    sm_dir = out_dir / f"{PROJECT_NAME}.SemanticModel"
    sm_def = sm_dir / "definition"
    rpt_dir = out_dir / f"{PROJECT_NAME}.Report"
    reg_dir = rpt_dir / "StaticResources" / "RegisteredResources"

    # Root .pbip & descriptors
    write_json(
        out_dir / f"{PROJECT_NAME}.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": f"{PROJECT_NAME}.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    write_json(
        sm_dir / "definition.pbism",
        {"version": "4.0", "settings": {}},
    )
    write_json(
        rpt_dir / "definition.pbir",
        {
            "version": "4.0",
            "datasetReference": {
                "byPath": {"path": f"../{PROJECT_NAME}.SemanticModel"},
                "byConnection": None,
            },
        },
    )

    # SemanticModel TMDL files
    write_text(sm_def / "database.tmdl", render_database_tmdl())
    write_text(sm_def / "model.tmdl", render_model_tmdl())
    write_text(sm_def / "cultures" / "en-US.tmdl", render_culture_tmdl())
    write_text(sm_def / "expressions.tmdl", render_expressions_tmdl(server, database))
    write_text(sm_def / "relationships.tmdl", render_relationships_tmdl())
    write_text(sm_def / "tables" / "_Metrics.tmdl", render_metrics_table_tmdl())
    for tbl in SOURCE_TABLES:
        write_text(sm_def / "tables" / f"{tbl['model_name']}.tmdl", render_source_table_tmdl(tbl))

    # Report PBIR-Legacy, Olist theme, landing/nav/portal SVGs, filter drawer/buttons, card icons & per-page backgrounds
    write_json(reg_dir / "RetailObservabilityTheme.json", build_theme())
    write_text(reg_dir / LANDING_BG_SVG, build_landing_svg_background())
    write_text(reg_dir / NAV_BACK_SVG, build_nav_pill_svg("Back", 92, kind="back"))
    write_text(reg_dir / NAV_HOME_SVG, build_nav_pill_svg("Home", 98, kind="home"))
    for pkey, dname, nlbl, _nx, nw, portal_svg, badge, desc1, desc2, meta_tag, accent, tint, icon_paths in DASHBOARD_NAV_SPECS:
        write_text(reg_dir / portal_svg, build_portal_card_svg(badge, dname, desc1, desc2, meta_tag, accent, tint, icon_paths))
        write_text(reg_dir / f"olist_nav_{pkey}_active.svg", build_nav_pill_svg(nlbl, nw, active=True))
        write_text(reg_dir / f"olist_nav_{pkey}_idle.svg", build_nav_pill_svg(nlbl, nw, active=False))
    write_text(reg_dir / FILTER_DRAWER_SVG, build_filter_drawer_svg())
    write_text(reg_dir / FILTER_BTN_SVG, build_filter_btn_svg())
    write_text(reg_dir / CLOSE_BTN_SVG, build_close_btn_svg())
    for svg_file, title, subtitle, badge in PAGE_SVGS:
        write_text(reg_dir / svg_file, build_olist_svg_background(title, subtitle, badge))
    for icon_file, (bg_tint, stroke_color, inner_paths) in CARD_ICON_SPECS.items():
        write_text(reg_dir / icon_file, build_card_icon_svg(bg_tint, stroke_color, inner_paths))
    write_json(rpt_dir / "report.json", build_report_json())


def main() -> None:
    default_out = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Generate Retail DE Monitoring & Governance Power BI Project (.pbip)")
    parser.add_argument("--server", default=DEFAULT_SERVER, help="Fabric SQL Analytics Endpoint server hostname")
    parser.add_argument("--database", default=DEFAULT_DATABASE, help="Lakehouse SQL database name")
    parser.add_argument("--out-dir", type=Path, default=default_out, help="Output directory for the .pbip project")
    args = parser.parse_args()

    generate_project(args.out_dir, args.server, args.database)
    print(f"Generated {PROJECT_NAME}.pbip cleanly at: {args.out_dir}")
    print(f"  - SemanticModel tables : {len(SOURCE_TABLES) + 1} (12 Lakehouse + _Metrics)")
    print(f"  - DAX measures         : {len(METRICS)}")
    print(f"  - Relationships        : {len(RELATIONSHIPS)} (acyclic)")
    print(f"  - Report pages         : 6 (1600x900 PBIR-Legacy)")


if __name__ == "__main__":
    main()
