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
PAGE_WIDTH = 1280
PAGE_HEIGHT = 720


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
    if objects:
        single_visual["objects"] = objects
    default_vc = {
        "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#E2E8F0'"}}}}}, "radius": {"expr": {"Literal": {"Value": "8D"}}}}}],
    }
    if title is not None:
        default_vc["title"] = [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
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


def make_banner(vid: str, title: str, subtitle: str, z: int = 0) -> dict[str, Any]:
    cfg = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": 16, "y": 8, "z": z, "width": 1248, "height": 60, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [{
                    "properties": {
                        "paragraphs": [
                            {
                                "textRuns": [{
                                    "value": title,
                                    "textStyle": {"fontWeight": "bold", "fontSize": "15pt", "color": "#FFFFFF"},
                                }]
                            },
                            {
                                "textRuns": [{
                                    "value": subtitle,
                                    "textStyle": {"fontSize": "9pt", "color": "#CBD5E1"},
                                }]
                            },
                        ]
                    }
                }]
            },
            "vcObjects": {
                "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}],
                "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}, "radius": {"expr": {"Literal": {"Value": "8D"}}}}}],
            },
        },
    }
    return {"config": json.dumps(cfg, separators=(",", ":")), "filters": "[]", "height": 60.0, "width": 1248.0, "x": 16.0, "y": 8.0, "z": float(z)}


def make_slicer(vid: str, x: int, y: int, w: int, h: int, z: int, entity: str, col: str, title: str) -> dict[str, Any]:
    qname = f"{entity}.{col}"
    sel = [{**field_col("t", col), "Name": qname}]
    objs = {
        "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
        "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }
    return _vc_shell(
        vid, x, y, w, h, z, z, "slicer",
        {"Values": [{"queryRef": qname, "active": True}]},
        sel, [("t", entity)], title=title, objects=objs,
    )


def make_card(vid: str, x: int, y: int, w: int, h: int, z: int, measure_name: str, label: str | None = None) -> dict[str, Any]:
    qname = f"_Metrics.{measure_name}"
    sel = [{**field_msr("m", measure_name), "Name": qname}]
    objs = {
        "labels": [{"properties": {"labelDisplayUnits": {"expr": {"Literal": {"Value": "1D"}}}, "fontSize": {"expr": {"Literal": {"Value": "20D"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}}}}],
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
) -> dict[str, Any]:
    cat_q = f"{cat_entity}.{cat_col}"
    sel: list[dict[str, Any]] = [{**field_col("c", cat_col), "Name": cat_q}]
    y_proj = []
    for m in measures:
        mq = f"_Metrics.{m}"
        sel.append({**field_msr("m", m), "Name": mq})
        y_proj.append({"queryRef": mq})
    from_ents = [("c", cat_entity), ("m", "_Metrics")]
    return _vc_shell(
        vid, x, y, w, h, z, z, visual_type,
        {"Category": [{"queryRef": cat_q, "active": True}], "Y": y_proj},
        sel, from_ents, title=title,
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


def build_pages() -> list[dict[str, Any]]:
    # --------------------------------------------------------------------------
    # PAGE 1: Executive Health & Layers (1280x720 non-overlapping grid)
    # Row 1: Banner y=10..64
    # Row 2: Slicers y=72..120 (3 slicers x=16..1264)
    # Row 3: 6 Primary KPI Cards y=128..214 (w=198, gap=12)
    # Row 4: 3 Data Quality Cards y=222..298 (w=408, gap=12)
    # Row 5: Two charts y=306..498 (Bar w=618, Column w=618)
    # Row 6: Line trend y=506..706 (w=530) + Layer Summary Table y=506..706 (w=706)
    # --------------------------------------------------------------------------
    p1_visuals = [
        make_banner(
            det_hex("p1_banner"),
            "Retail Lakehouse Platform — Data Engineering Health & Medallion Overview",
            "Live monitoring across Bronze, Bronze Stream, Silver, Quarantine, Gold, Gov & Ops (Snapshot-Deduplicated)",
            z=0,
        ),
        make_slicer(det_hex("p1_s1"), 16, 76, 408, 64, 1, "ops_fact_table_inventory_snapshot", "medallion_layer", "Medallion Layer"),
        make_slicer(det_hex("p1_s2"), 436, 76, 408, 64, 2, "gov_dim_business_domain", "domain_name", "Business Domain"),
        make_slicer(det_hex("p1_s3"), 856, 76, 408, 64, 3, "ops_fact_table_inventory_snapshot", "freshness_sla_status", "Freshness SLA"),
        make_card(det_hex("p1_c1"), 16, 148, 198, 84, 4, "Platform Health Score", "Health Score (0-100)"),
        make_card(det_hex("p1_c2"), 226, 148, 198, 84, 5, "Total Tables (Latest)", "Delta Tables"),
        make_card(det_hex("p1_c3"), 436, 148, 198, 84, 6, "Total Views (Latest)", "Analytical Views"),
        make_card(det_hex("p1_c4"), 646, 148, 198, 84, 7, "Total Rows (Latest)", "Total Rows"),
        make_card(det_hex("p1_c5"), 856, 148, 198, 84, 8, "Total Columns (Latest)", "Total Columns"),
        make_card(det_hex("p1_c6"), 1066, 148, 198, 84, 9, "Total Storage (MB)", "Storage Size (MB)"),
        make_card(det_hex("p1_q1"), 16, 240, 408, 72, 10, "Latest Financial Parity", "Silver vs Gold Financial Parity"),
        make_card(det_hex("p1_q2"), 436, 240, 408, 72, 11, "Latest SCD2 Integrity", "dim_customer SCD2 Integrity"),
        make_card(det_hex("p1_q3"), 856, 240, 408, 72, 12, "Total Quarantine Rows", "Quarantined Rows Requiring Triage"),
        make_chart(
            det_hex("p1_ch1"), "clusteredBarChart", 16, 320, 618, 190, 13,
            "Total Rows by Medallion Layer (Latest Snapshot)",
            "ops_fact_table_inventory_snapshot", "medallion_layer", ["Total Rows (Latest)"],
        ),
        make_chart(
            det_hex("p1_ch2"), "clusteredColumnChart", 646, 320, 618, 190, 14,
            "Tables vs Views Count by Medallion Layer",
            "ops_fact_table_inventory_snapshot", "medallion_layer", ["Total Tables (Latest)", "Total Views (Latest)"],
        ),
        make_chart(
            det_hex("p1_ch3"), "lineChart", 16, 518, 530, 192, 15,
            "Platform Health Score Trend Across Collector Runs",
            "ops_fact_pipeline_run_audit", "run_started_at", ["Platform Health Score"],
        ),
        make_table(
            det_hex("p1_tbl1"), 558, 518, 706, 192, 16,
            "Medallion Layer Breakdown (Latest Snapshot)",
            [("ops_fact_table_inventory_snapshot", "medallion_layer")],
            ["Total Tables (Latest)", "Total Views (Latest)", "Total Rows (Latest)", "Total Columns (Latest)", "Total Storage (MB)", "Stale Objects Count"],
        ),
    ]

    p2_visuals = [
        make_banner(
            det_hex("p2_banner"),
            "Table, View, Column Schema & Bronze ADLS File Inventory",
            "Inspect per-object row/column counts, Delta file counts, Freshness SLA, Schema Snapshot types, and 11 Bronze ADLS folders",
            z=0,
        ),
        make_slicer(det_hex("p2_s1"), 16, 76, 303, 64, 1, "ops_fact_table_inventory_snapshot", "medallion_layer", "Medallion Layer"),
        make_slicer(det_hex("p2_s2"), 331, 76, 303, 64, 2, "ops_fact_table_inventory_snapshot", "object_type", "Object Type"),
        make_slicer(det_hex("p2_s3"), 646, 76, 303, 64, 3, "ops_fact_table_inventory_snapshot", "freshness_sla_status", "Freshness SLA"),
        make_slicer(det_hex("p2_s4"), 961, 76, 303, 64, 4, "ops_fact_table_inventory_snapshot", "schema_name", "Schema Name"),
        make_card(det_hex("p2_c1"), 16, 148, 303, 82, 5, "Total Objects (Latest)", "Tables + Views"),
        make_card(det_hex("p2_c2"), 331, 148, 303, 82, 6, "Bronze Total Files", "ADLS Bronze Files"),
        make_card(det_hex("p2_c3"), 646, 148, 303, 82, 7, "Bronze Total Size (MB)", "ADLS Bronze Size (MB)"),
        make_card(det_hex("p2_c4"), 961, 148, 303, 82, 8, "Error Objects Count", "Failed Inspection Objects"),
        make_table(
            det_hex("p2_tbl1"), 16, 238, 1248, 242, 9,
            "Lakehouse Object Inventory (Tables & Views)",
            [
                ("ops_fact_table_inventory_snapshot", "full_name"),
                ("ops_fact_table_inventory_snapshot", "medallion_layer"),
                ("ops_fact_table_inventory_snapshot", "object_type"),
                ("ops_fact_table_inventory_snapshot", "table_format"),
                ("ops_fact_table_inventory_snapshot", "freshness_sla_status"),
                ("ops_fact_table_inventory_snapshot", "collection_status"),
            ],
            ["Total Rows (Latest)", "Total Columns (Latest)", "Total Delta Files (Latest)", "Total Storage (MB)", "Avg Hours Since Update"],
        ),
        make_table(
            det_hex("p2_tbl2"), 16, 488, 750, 222, 10,
            "Bronze ADLS Gen2 / OneLake Shortcut Folder Monitor (11 Sources)",
            [
                ("ops_fact_bronze_file_inventory", "bronze_domain"),
                ("ops_fact_bronze_file_inventory", "entity_name"),
                ("ops_fact_bronze_file_inventory", "file_format"),
                ("ops_fact_bronze_file_inventory", "folder_status"),
                ("ops_fact_bronze_file_inventory", "latest_file_name"),
            ],
            ["Bronze Total Files", "Bronze Total Size (MB)"],
        ),
        make_chart(
            det_hex("p2_ch1"), "clusteredBarChart", 778, 488, 486, 222, 11,
            "Column Schema Distribution by Spark Data Type",
            "ops_fact_column_schema_snapshot", "data_type", ["Schema Columns (Latest)"],
        ),
    ]

    p3_visuals = [
        make_banner(
            det_hex("p3_banner"),
            "Delta Transaction Tracing & Pipeline Audit Logs",
            "Track DESCRIBE HISTORY commits (MERGE INTO, WRITE, STREAMING), row-level deltas, written MB, and collector audit history",
            z=0,
        ),
        make_slicer(det_hex("p3_s1"), 16, 76, 408, 64, 1, "ops_fact_delta_operation_trace", "medallion_layer", "Medallion Layer"),
        make_slicer(det_hex("p3_s2"), 436, 76, 408, 64, 2, "ops_fact_delta_operation_trace", "operation", "Delta Operation"),
        make_slicer(det_hex("p3_s3"), 856, 76, 408, 64, 3, "ops_fact_delta_operation_trace", "full_name", "Table Full Name"),
        make_card(det_hex("p3_c1"), 16, 148, 240, 82, 4, "Total Delta Commits", "Delta Commits"),
        make_card(det_hex("p3_c2"), 268, 148, 240, 82, 5, "Total Rows Inserted", "Rows Inserted"),
        make_card(det_hex("p3_c3"), 520, 148, 240, 82, 6, "Total Rows Updated", "Rows Updated"),
        make_card(det_hex("p3_c4"), 772, 148, 240, 82, 7, "Total Data Written (MB)", "Data Written (MB)"),
        make_card(det_hex("p3_c5"), 1024, 148, 240, 82, 8, "Latest Run Duration (sec)", "Audit Duration (sec)"),
        make_chart(
            det_hex("p3_ch1"), "clusteredBarChart", 16, 238, 618, 172, 9,
            "Delta Commits by Operation Type",
            "ops_fact_delta_operation_trace", "operation", ["Total Delta Commits"],
        ),
        make_chart(
            det_hex("p3_ch2"), "clusteredBarChart", 646, 238, 618, 172, 10,
            "Rows Inserted vs Updated by Table",
            "ops_fact_delta_operation_trace", "full_name", ["Total Rows Inserted", "Total Rows Updated"],
        ),
        make_table(
            det_hex("p3_tbl1"), 16, 418, 1248, 144, 11,
            "Delta Commit Operation Trace Log",
            [
                ("ops_fact_delta_operation_trace", "commit_ts"),
                ("ops_fact_delta_operation_trace", "full_name"),
                ("ops_fact_delta_operation_trace", "delta_version"),
                ("ops_fact_delta_operation_trace", "operation"),
                ("ops_fact_delta_operation_trace", "execution_source"),
                ("ops_fact_delta_operation_trace", "user_name"),
            ],
            ["Total Rows Inserted", "Total Rows Updated", "Total Data Written (MB)", "Avg Commit Duration (sec)"],
        ),
        make_table(
            det_hex("p3_tbl2"), 16, 570, 1248, 140, 12,
            "Pipeline Collector Run Audit History",
            [
                ("ops_fact_pipeline_run_audit", "run_started_at"),
                ("ops_fact_pipeline_run_audit", "collection_trigger"),
                ("ops_fact_pipeline_run_audit", "pipeline_run_id"),
                ("ops_fact_pipeline_run_audit", "status"),
                ("ops_fact_pipeline_run_audit", "platform_health_score"),
                ("ops_fact_pipeline_run_audit", "financial_parity_passed"),
                ("ops_fact_pipeline_run_audit", "scd2_integrity_passed"),
                ("ops_fact_pipeline_run_audit", "summary_notes"),
            ],
            None,
        ),
    ]

    p4_visuals = [
        make_banner(
            det_hex("p4_banner"),
            "Multi-Domain Governance, OneLake Security & Bilingual Business Glossary",
            "Explore Business Domains, OneLake Security Read Roles, Data Owners/Stewards, PII Candidates, and 25 Approved KPIs",
            z=0,
        ),
        make_slicer(det_hex("p4_s1"), 16, 76, 303, 64, 1, "gov_dim_business_domain", "domain_name", "Business Domain"),
        make_slicer(det_hex("p4_s2"), 331, 76, 303, 64, 2, "gov_dim_business_domain", "onelake_security_role", "OneLake Security Role"),
        make_slicer(det_hex("p4_s3"), 646, 76, 303, 64, 3, "gov_dim_data_asset", "pii_classification", "PII Classification"),
        make_slicer(det_hex("p4_s4"), 961, 76, 303, 64, 4, "gov_dim_business_glossary", "category", "Glossary Category"),
        make_card(det_hex("p4_c1"), 16, 148, 240, 82, 5, "Business Domains Count", "Business Domains"),
        make_card(det_hex("p4_c2"), 268, 148, 240, 82, 6, "Approved Glossary KPIs", "Approved Glossary Terms"),
        make_card(det_hex("p4_c3"), 520, 148, 240, 82, 7, "Glossary Lineage Links", "KPI-to-Column Links"),
        make_card(det_hex("p4_c4"), 772, 148, 240, 82, 8, "Documentation Coverage %", "Asset Documentation %"),
        make_card(det_hex("p4_c5"), 1024, 148, 240, 82, 9, "PII Candidate Columns", "PII Candidate Columns"),
        make_table(
            det_hex("p4_tbl1"), 16, 238, 1248, 144, 10,
            "Multi-Domain Ownership, OneLake Security & Governance Coverage",
            [
                ("gov_dim_business_domain", "domain_id"),
                ("gov_dim_business_domain", "domain_name"),
                ("gov_dim_business_domain", "onelake_security_role"),
                ("gov_dim_business_domain", "data_owner"),
                ("gov_dim_business_domain", "data_steward"),
            ],
            ["Governed Assets Count", "Promoted Assets Count", "Approved Glossary KPIs", "PII Candidate Columns", "Cataloged Columns Count"],
        ),
        make_table(
            det_hex("p4_tbl2"), 16, 390, 706, 320, 11,
            "Official Bilingual Business Glossary (25 Terms & KPIs)",
            [
                ("gov_dim_business_glossary", "term_id"),
                ("gov_dim_business_glossary", "term_name"),
                ("gov_dim_business_glossary", "term_name_ar"),
                ("gov_dim_business_glossary", "category"),
                ("gov_dim_business_glossary", "canonical_table"),
                ("gov_dim_business_glossary", "calculation_formula"),
                ("gov_dim_business_glossary", "unit_of_measure"),
            ],
            None,
        ),
        make_table(
            det_hex("p4_tbl3"), 734, 390, 530, 320, 12,
            "KPI-to-Column Lineage & Impact Analysis",
            [
                ("gov_bridge_glossary_column_lineage", "term_id"),
                ("gov_bridge_glossary_column_lineage", "full_table_name"),
                ("gov_bridge_glossary_column_lineage", "column_name"),
                ("gov_bridge_glossary_column_lineage", "lineage_role"),
                ("gov_bridge_glossary_column_lineage", "notes"),
            ],
            None,
        ),
    ]

    pages_spec = [
        ("Executive Health & Layers", p1_visuals),
        ("Inventory, Schema & Bronze", p2_visuals),
        ("Delta Tracing & Logs", p3_visuals),
        ("Governance & Glossary", p4_visuals),
    ]

    sections: list[dict[str, Any]] = []
    for idx, (display_name, visuals) in enumerate(pages_spec):
        sections.append({
            "config": "{}",
            "displayName": display_name,
            "displayOption": 1,
            "filters": "[]",
            "height": float(PAGE_HEIGHT),
            "name": det_hex(f"page::{display_name}"),
            "ordinal": idx,
            "visualContainers": visuals,
            "width": float(PAGE_WIDTH),
        })
    return sections


def build_theme() -> dict[str, Any]:
    return {
        "name": "RetailObservabilityTheme",
        "dataColors": [
            "#0D9488",
            "#2563EB",
            "#D97706",
            "#059669",
            "#7C3AED",
            "#DC2626",
            "#0284C7",
            "#475569",
        ],
        "background": "#F8FAFC",
        "foreground": "#0F172A",
        "tableAccent": "#0D9488",
        "good": "#059669",
        "neutral": "#D97706",
        "bad": "#DC2626",
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": "#E2E8F0"}}, "radius": 8}],
                    "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 11, "fontColor": {"solid": {"color": "#0F172A"}}}],
                }
            },
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#F8FAFC"}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": "#E2E8F0"}}, "transparency": 0}],
                }
            },
        },
    }


def build_report_json() -> dict[str, Any]:
    report_config = {
        "version": "5.55",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU06", "version": "5.55", "type": 2},
            "customTheme": {"name": "RetailObservabilityTheme", "version": "5.55", "type": 1},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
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
                    "items": [
                        {
                            "name": "RetailObservabilityTheme",
                            "path": "RetailObservabilityTheme.json",
                            "type": 201,
                        }
                    ],
                    "name": "RegisteredResources",
                    "type": 1,
                }
            },
        ],
        "sections": build_pages(),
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

    # Report PBIR-Legacy & theme
    write_json(rpt_dir / "StaticResources" / "RegisteredResources" / "RetailObservabilityTheme.json", build_theme())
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
    print(f"  - SemanticModel tables : {len(SOURCE_TABLES) + 1} (10 ops/gov + _Metrics)")
    print(f"  - DAX measures         : {len(METRICS)}")
    print(f"  - Relationships        : {len(RELATIONSHIPS)} (acyclic)")
    print(f"  - Report pages         : 4 (1280x720 PBIR-Legacy)")


if __name__ == "__main__":
    main()
