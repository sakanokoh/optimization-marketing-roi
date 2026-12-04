# Marketing ROI Data Pipeline

This project measures the return on investment of marketing campaigns. It brings together ad performance, budgets, CRM contacts, website activity and orders, then computes the revenue and ROI of each campaign and channel.

## Architecture

![Architecture](docs/images/architecture.png)

CSV exports are loaded in batch and website events are streamed through Kafka. Spark writes the raw (bronze) and cleaned (silver) layers as Delta Lake tables. dbt builds the gold layer in SQL: facts, dimensions and ROI. Airflow schedules and runs every step, and everything runs locally with Docker Compose.

The choices behind this design are recorded in [docs/decisions](docs/decisions).

## Data

The project works on six sources that share common keys (`campaign_id`, `channel`, `user_id`, `session_id`, `order_id`):

| File | Content |
| --- | --- |
| `crm.csv` | contacts, leads and customers |
| `ads.csv` | daily impressions, clicks and cost per campaign and channel |
| `budget.csv` | planned budget per campaign and channel |
| `sessions.csv` | website visits and their traffic source |
| `events.csv` | user actions during each visit |
| `orders.csv` | orders and refunds |

The data is simulated and reproducible. Like real exports, it contains quality issues: duplicates, inconsistent values, missing values, late events, test records. How it is built is described in [docs/data_generation.md](docs/data_generation.md).

## Getting started

Requires Python 3.10 or later and Docker.

### Generate the data

```bash
git clone https://github.com/sakanokoh/optimization-marketing-roi.git
cd optimization-marketing-roi
pip install -e .
python -m data_generator
```

The files are written to `raw_data/` (about 275 MB, around one minute). This folder is not versioned: the command rebuilds exactly the same files on any machine.

Options:

| Option | Default | Effect |
| --- | --- | --- |
| `--seed` | 42 | seed of the random generator; same seed, same files |
| `--users` | 50000 | number of CRM contacts |
| `--output` | `raw_data/` | output folder |
| `--no-issues` | off | write the clean data, without quality issues |

To also get the clean version, for example to check a cleaning step against it:

```bash
python -m data_generator --no-issues --output clean_data
```

### Check the Spark environment

Spark and Delta Lake run in Docker. To build the image and check that Spark can write and read a Delta table:

```bash
docker compose run --rm spark python scripts/check_delta.py
```

The output ends with a two-row table and its history (`0 | WRITE`). Delta tables are written to `lakehouse/`, which is not versioned.

## Running the pipeline

Load the CSV exports into the bronze layer, as Delta tables in `lakehouse/bronze/`. The sources are listed in `config/sources.yml`.

```bash
docker compose run --rm spark python -m pipeline.bronze.ingest          # every source
docker compose run --rm spark python -m pipeline.bronze.ingest orders   # one source
```

Bronze keeps the data as it was exported: every column is read as text, and two columns are added, `_source_file` and `_ingest_at`.

## Project structure

```
config/     pipeline configuration
docker/     Docker images
docs/       documentation
scripts/    utility scripts
src/        source code (data generator, pipeline)
raw_data/   generated data, not versioned
lakehouse/  Delta tables, not versioned
```