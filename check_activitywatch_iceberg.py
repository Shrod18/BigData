from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .appName("CheckActivityWatchIceberg")
    .config(
        "spark.jars.packages",
        ",".join([
            "org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.11.0",
            "org.apache.hadoop:hadoop-aws:3.3.4",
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
    .getOrCreate()
)

spark.sparkContext.setLogLevel("ERROR")

print("\n===== NOMBRE D'EVENEMENTS =====")
spark.sql("""
SELECT COUNT(*) AS total
FROM rustfs.activitywatch.events
""").show()

print("\n===== DERNIERS EVENEMENTS =====")
spark.sql("""
SELECT
    event_timestamp,
    bucket_type,
    app,
    status,
    duration,
    active_seconds,
    afk_seconds
FROM rustfs.activitywatch.events
ORDER BY event_timestamp DESC
LIMIT 10
""").show(truncate=False)

spark.stop()
