# ADR-005 — Phased MVP Delta Execution & Deferred Iceberg v2 Compatibility Gate

- **Status:** Accepted (Updates operational MVP format in ADR-001; preserves ADLS Gen2 Apache Iceberg v2 as Deferred Phase 2 Target)
- **Decision date:** 13 December 2026
- **Owners:** Project owner / platform team

## Context
`ADR-001` (`18 November 2026`) and `ARCHITECTURE_BASELINE.md` establish **ADLS Gen2 + Apache Iceberg v2** as the target canonical cross-platform table format. During live MVP delivery inside Microsoft Fabric (`Retail_Analytics_Lakehouse`), the team implemented:
- **Canonical Bronze physical storage on ADLS Gen2** (`stolistlakehouse01/retail-lakehouse/bronze/`) partitioned across 6 business domains (`crm`, `sales`, `catalog`, `reference`, `marketing`, `reviews`) and exposed via a zero-copy **OneLake Files Shortcut** (`Files/bronze/...`).
- **Fabric-managed Delta Lake tables** across Silver (`11/11` batch entities + streaming), Gold (`Scenario 2: 4 Dimensions + 3 Facts + 2 Views`), Governance (`gov.*`), and Observability (`ops.*`).

Continuing with an undocumented gap between "target Iceberg" and "executed Delta" creates ambiguity during external architectural reviews.

## Decision
1. **Explicit Phased Execution Boundary:**
   - **Phase 1 (Implemented MVP — Active Today):** ADLS Gen2 (`retail-lakehouse/bronze/`, Parquet & JSON) is the canonical physical Bronze store. Microsoft Fabric Spark executes Silver, Gold (including SCD Type 2 and `Delta MERGE INTO` incremental pipelines), Streaming, and Governance/Observability using **Fabric Managed Delta Lake** inside `Retail_Analytics_Lakehouse`.
   - **Phase 2 (Deferred Compatibility & Benchmark Gate):** Validating **Apache Iceberg v2** canonical Silver/Gold tables on ADLS Gen2 (`retail-lakehouse/silver/`, `retail-lakehouse/gold/`), Apache Polaris catalog connectivity, and **ClickHouse Cloud** direct Iceberg vs. selective `MergeTree` serving benchmarks remains explicitly deferred until post-MVP hardening and user approval.
2. **Preserve Single Source of Truth Ownership:**
   - Do **not** mirror full ADLS Bronze files into OneLake storage (retain the OneLake Zero-Copy Files Shortcut).
   - Do **not** silently retrofit or break working Fabric Delta pipelines just to force Iceberg before compatibility benchmarks prove engine support.
   - Keep dataset scopes explicit across all docs and portals: **Olist Historical Baseline (2016–2018)** vs. **Combined Live + Simulator Backfill (2016–2026)**.

## Consequences
- Every repository README, Architecture diagram, notebook inventory, and GitHub Pages portal page clearly states **Delta (Active MVP)** vs. **Iceberg v2 + ClickHouse Cloud (Phase 2 Gate)** with zero ambiguity.
- Reconciliation checks (`04_NB_E2E_Reconciliation_Gate.ipynb`) validate end-to-end integrity across SQL Server/MongoDB -> ADLS Bronze -> Fabric Delta Silver -> Fabric Delta Gold -> Power BI PBIP before Phase 2 Iceberg/ClickHouse experimentation starts.
