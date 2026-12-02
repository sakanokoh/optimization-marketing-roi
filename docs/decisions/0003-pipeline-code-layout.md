# 0003 - Pipeline code layout

Status: accepted
Date: 2026-12-02

## Context

The pipeline will have many Spark jobs: each source goes to bronze, then to silver. The jobs share code (Spark session, paths, Delta writes) and must be testable and runnable from Airflow. A dbt project and Airflow DAGs will be added later. Today, `src/` only contains the data generator.

## Options considered

1. **Independent scripts**: one self-contained file per job.
2. **Python package by layer**: shared code in one place, one module per job, organised in bronze and silver.
3. **Metadata-driven pipeline**: one generic job driven by a configuration file that describes every source.

## Decision

Option 2, with option 3 used for the bronze layer only.

```
config/
  sources.yml          sources to ingest: path, format, schema
src/
  data_generator/      the data generator, moved from src/
  pipeline/
    common/            Spark session, paths, shared functions
    bronze/            one generic ingestion job driven by sources.yml
    silver/            one module per source
tests/
```

The dbt project and the Airflow DAGs will get their own top-level folders.

## Reasons

- Bronze does the same thing for every CSV source: read the file as it is, add load metadata, write a Delta table. Only the path, name and schema change, so one generic job driven by configuration avoids repeating the same code for each source.
- Silver fixes problems that are specific to each source (duplicate Kafka events, French date format, test accounts). This logic is clearer as code, one module per source.
- Shared code is written once and each job stays short.
- A package can be imported by pytest and by Airflow.
- The layout follows the architecture: bronze, silver, then gold in dbt.

## Consequences

- The data generator moves to `src/data_generator/`. Its command, paths and documentation are updated.
- Website events arrive through Kafka, not as a CSV file, so their bronze job is separate from the generic one.
- The generic bronze job only covers what the CSV sources share. If a source needs special handling at that stage, it gets its own job rather than more options in the configuration.
