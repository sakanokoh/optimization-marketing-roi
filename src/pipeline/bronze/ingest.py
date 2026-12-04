"""Load the CSV exports into bronze Delta tables, as they are.

    python -m pipeline.bronze.ingest            # every source in config/sources.yml
    python -m pipeline.bronze.ingest orders     # only the sources given
"""
import argparse

from pyspark.sql import functions as F

from pipeline.common.config import PROJECT_ROOT, load_sources, table_path
from pipeline.common.spark import get_spark


def ingest(spark, name: str, source: dict) -> int:
    """Copy one CSV export into its bronze table and return its number of rows."""
    df = (
        spark.read
        .option("header", "true")                 # first line holds the column names
        .csv(str(PROJECT_ROOT / source["path"]))  # no schema: every column stays text
        .withColumn("_source_file", F.col("_metadata.file_path"))
        .withColumn("_ingest_at", F.current_timestamp())
    )

    path = table_path("bronze", name)
    (
        df.write.format("delta")
        .mode("overwrite")                     # each export is complete
        .option("overwriteSchema", "true")     # the export's columns may change
        .save(path)
    )

    return spark.read.format("delta").load(path).count()


def main():
    parser = argparse.ArgumentParser(description="Load CSV exports into the bronze layer.")
    parser.add_argument("sources", nargs="*", help="source names (default: all)")
    args = parser.parse_args()

    sources = load_sources()
    names = args.sources or list(sources)
    unknown = sorted(set(names) - set(sources))

    if unknown:
        parser.error(f"unknown source(s): {', '.join(unknown)}")
    
    spark = get_spark("bronze-ingest")
    for name in names:
        n_rows = ingest(spark, name, sources[name])
        print(f"bronze.{name}: {n_rows} rows -> {table_path('bronze', name)}")
    spark.stop()


if __name__ == "__main__":
    main()