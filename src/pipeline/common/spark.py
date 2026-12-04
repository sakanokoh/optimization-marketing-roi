"""Spark session shared by every job."""

from pyspark.sql import SparkSession


def get_spark(app_name: str) -> SparkSession:
    """Start the Spark session, or reuse the running one.

    Delta Lake is already enabled by spark-defaults.conf in the image.
    """
    return SparkSession.builder.appName(app_name).getOrCreate()