"""Profile bronze.orders: key uniqueness, empty values, formats, amounts and links to the CRM.

    docker compose run --rm spark python scripts/profile_orders.py
"""

from pyspark.sql import functions as F
from pipeline.common.spark import get_spark
from pipeline.common.config import table_path



spark = get_spark("orders-profile")

df = spark.read.format("delta").load(table_path("bronze", "orders"))

# df.show()

# 1- number of orders and number of order_id distincts values

df.agg(F.count("*").alias("total_orders"),
       F.countDistinct("order_id").alias("distinct_order_ids")).show()

# 2- Empty values in the dataset by column

null_counts = df.agg(*[
    F.count(F.when(F.col(c).isNull(), 1)).alias(c)
    for c in df.columns
])
null_counts.show()

# 3- value by status
df.groupBy("status").count().show()

# 4- Date format
other_format = df.filter(F.col("created_at").contains("/"))
print(f"created_at with a '/': {other_format.count()}")
other_format.select("created_at").show(5)

# 5- Amount
amounts = df.withColumn("amount_num", F.col("amount").cast("double"))

amounts.agg(
    F.min("amount_num").alias("min"),
    F.max("amount_num").alias("max"),
    F.count(F.when(F.col("amount_num").isNull(), 1)).alias("not_a_number"),
).show()

amounts.groupBy("amount_num").count().orderBy(F.desc("count")).show(5)

# 6- orders without sessions
no_session = df.filter(F.col("session_id").isNull())
no_session.groupBy("user_id").count().show()
no_session.agg(F.sum(F.col("amount").cast("double")).alias("total_amount")).show()

# 7- Do customers in the orders dataset exist in the CRM dataset?
crm = spark.read.format("delta").load(table_path("bronze", "crm"))
unknown_users = df.join(crm, on="user_id", how="left_anti")
print(f"orders whose user_id is not in the CRM: {unknown_users.count()}")


spark.stop()