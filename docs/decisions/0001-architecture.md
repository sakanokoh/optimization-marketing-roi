# 0001 - Data architecture

Status: accepted
Date: 2026-11-28

## Context

The pipeline ingests six sources: five CSV exports (CRM, ads, budget, sessions, orders) and website events that arrive in real time through Kafka. The raw data contains quality issues (duplicates, late events, inconsistent values, test records) that must be fixed before any analysis. The final tables must give the revenue and ROI of each campaign and channel, under several attribution models. Everything runs locally with Docker.

## Options considered

1. **Lakehouse**: Delta Lake tables processed with Spark, organised in bronze, silver and gold layers.
2. **Data warehouse with ELT**: raw data loaded into a database (PostgreSQL or DuckDB), then transformed in SQL with dbt.
3. **Hybrid**: Spark and Delta Lake for ingestion and cleaning, dbt for the business models.

## Decision

Option 3. Spark writes the bronze and silver layers as Delta Lake tables. dbt builds the gold layer in SQL from the silver tables. Airflow orchestrates both.

## Reasons

- Ingestion and cleaning are engineering problems: reading a Kafka stream, removing duplicate events, handling late events. Spark Structured Streaming and Delta Lake handle them directly, for example with `MERGE` to insert an event only once.
- ROI and attribution are business rules. Written in SQL, they can be read and checked by an analyst who does not know Spark.
- dbt adds tests, documentation and lineage to the gold layer. The consistency rules of the data become dbt tests, and each attribution model is a separate SQL model that can be compared with the others.
- Spark with Delta Lake on one side and dbt on the other are both widely used in data teams.

## Consequences

- The data volume, about 275 MB per quarter, does not require Spark. Spark is used for the streaming part and for a design that can handle more data, not for the current size.
- There are more components to install, configure and keep running than with a single warehouse.
- To limit this risk, the pipeline is built one source at a time, from ingestion to gold, starting with orders.
- The dbt adapter that reads the silver tables (DuckDB or Spark) will be chosen in a later decision.
