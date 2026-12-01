FROM python:3.11-slim-bookworm

#Spark runs on Java
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless curl \
    && rm -rf /var/lib/apt/lists/*

#Python libraries, pinned in requirements.txt
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt


# Delta Lake jars, added to Spark's own jar folder so every session loads them.
# Since Delta 4.1, the delta-spark jar is built for one Spark version (4.1 here).
ARG DELTA_VERSION=4.4.1
ARG SPARK_VERSION=4.1
RUN SPARK_JARS=$(python -c "import os, pyspark; print(os.path.join(os.path.dirname(pyspark.__file__), 'jars'))") \
    && curl -fsSL -o "$SPARK_JARS/delta-spark_${SPARK_VERSION}_2.13-$DELTA_VERSION.jar" \
       "https://repo1.maven.org/maven2/io/delta/delta-spark_${SPARK_VERSION}_2.13/$DELTA_VERSION/delta-spark_${SPARK_VERSION}_2.13-$DELTA_VERSION.jar" \
    && curl -fsSL -o "$SPARK_JARS/delta-storage-$DELTA_VERSION.jar" \
       "https://repo1.maven.org/maven2/io/delta/delta-storage/$DELTA_VERSION/delta-storage-$DELTA_VERSION.jar"


# Spark settings that enable Delta Lake
ENV SPARK_CONF_DIR=/opt/spark/conf
COPY spark-defaults.conf $SPARK_CONF_DIR/spark-defaults.conf

WORKDIR /app