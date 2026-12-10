from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col,
    from_json,
    current_timestamp,
    to_timestamp,
)
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    DoubleType,
    LongType,
)

BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)

TOPIC = "activitywatch.processed"
TABLE = "rustfs.activitywatch.events"

CHECKPOINT = (
    "/home/pauline/.local/state/bigdata/"
    "checkpoints/activitywatch-iceberg"
)

schema = StructType([
    StructField("source", StringType(), True),
    StructField("bucket_type", StringType(), True),
    StructField("timestamp", StringType(), True),
    StructField("duration", DoubleType(), True),
    StructField("app", StringType(), True),
    StructField("title", StringType(), True),
    StructField("status", StringType(), True),
    StructField("hostname", StringType(), True),
    StructField("event_id", LongType(), True),
    StructField("active_seconds", DoubleType(), True),
    StructField("afk_seconds", DoubleType(), True),
])

spark = (
    SparkSession.builder
    .master("local[*]")
    .appName("ActivityWatchStreaming")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .config(
        "spark.jars.packages",
        ",".join([
            "org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.11.0",
            "org.apache.hadoop:hadoop-aws:3.3.4",
            "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9",
        ])
    )
    .config(
        "spark.sql.extensions",
        "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
    )
    .config(
        "spark.sql.catalog.rustfs",
        "org.apache.iceberg.spark.SparkCatalog",
    )
    .config(
        "spark.sql.catalog.rustfs.type",
        "hadoop",
    )
    .config(
        "spark.sql.catalog.rustfs.warehouse",
        "s3a://opencode-data/spark-warehouse",
    )
    .config(
        "spark.hadoop.fs.s3a.endpoint",
        "http://127.0.0.1:9000",
    )
    .config(
        "spark.hadoop.fs.s3a.access.key",
        "rustfsadmin",
    )
    .config(
        "spark.hadoop.fs.s3a.secret.key",
        "rustfsadmin",
    )
    .config(
        "spark.hadoop.fs.s3a.path.style.access",
        "true",
    )
    .config(
        "spark.hadoop.fs.s3a.connection.ssl.enabled",
        "false",
    )
    .config(
        "spark.hadoop.fs.s3a.impl",
        "org.apache.hadoop.fs.s3a.S3AFileSystem",
    )
    .getOrCreate()
)

spark.sparkContext.setLogLevel("WARN")

spark.sql("""
CREATE NAMESPACE IF NOT EXISTS rustfs.activitywatch
""")

spark.sql("""
CREATE TABLE IF NOT EXISTS rustfs.activitywatch.events (
    source STRING,
    bucket_type STRING,
    event_timestamp TIMESTAMP,
    duration DOUBLE,
    app STRING,
    title STRING,
    status STRING,
    hostname STRING,
    event_id BIGINT,
    active_seconds DOUBLE,
    afk_seconds DOUBLE,
    kafka_partition INT,
    kafka_offset BIGINT,
    ingested_at TIMESTAMP
)
USING iceberg
""")

raw = (
    spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", BROKERS)
    .option("subscribe", TOPIC)
    .option("startingOffsets", "earliest")
    .option("failOnDataLoss", "false")
    .load()
)

parsed = (
    raw
    .select(
        from_json(
            col("value").cast("string"),
            schema
        ).alias("data"),
        col("partition").alias("kafka_partition"),
        col("offset").alias("kafka_offset"),
    )
    .select(
        col("data.source").alias("source"),
        col("data.bucket_type").alias("bucket_type"),
        to_timestamp(
            col("data.timestamp")
        ).alias("event_timestamp"),
        col("data.duration").alias("duration"),
        col("data.app").alias("app"),
        col("data.title").alias("title"),
        col("data.status").alias("status"),
        col("data.hostname").alias("hostname"),
        col("data.event_id").alias("event_id"),
        col("data.active_seconds").alias("active_seconds"),
        col("data.afk_seconds").alias("afk_seconds"),
        col("kafka_partition"),
        col("kafka_offset"),
        current_timestamp().alias("ingested_at"),
    )
)

def write_iceberg(batch_df, batch_id):
    count = batch_df.count()

    if count == 0:
        return

    print(
        f"[ACTIVITYWATCH/SPARK] "
        f"Batch {batch_id} : {count} événement(s)"
    )

    (
        batch_df
        .select(
            "source",
            "bucket_type",
            "event_timestamp",
            "duration",
            "app",
            "title",
            "status",
            "hostname",
            "event_id",
            "active_seconds",
            "afk_seconds",
            "kafka_partition",
            "kafka_offset",
            "ingested_at",
        )
        .writeTo(TABLE)
        .append()
    )

query = (
    parsed.writeStream
    .foreachBatch(write_iceberg)
    .option("checkpointLocation", CHECKPOINT)
    .trigger(processingTime="10 seconds")
    .start()
)

print()
print("============================================")
print(" ActivityWatch → Spark → Iceberg actif")
print("============================================")
print(f"Topic : {TOPIC}")
print(f"Table : {TABLE}")
print()

query.awaitTermination()
