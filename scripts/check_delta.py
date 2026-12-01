"""Check that Spark and Delta Lake work in the container."""

from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("check-delta").getOrCreate()
path = "/app/lakehouse/_check/delta_table"

# write a small Delta table
df = spark.createDataFrame([(1, "a"), (2, "b")], ["id", "value"])
df.write.format("delta").mode("overwrite").save(path)

# read it back, then show its history
spark.read.format("delta").load(path).show()
spark.sql(f"DESCRIBE HISTORY delta.`{path}`").select("version", "operation").show()

spark.stop()