# 0002 - Local Spark environment

Status: accepted
Date: 2026-11-30

## Context

The Spark jobs read the CSV exports and write Delta Lake tables. They must run the same way on any machine with Docker, and later be triggered by Airflow. The development machine has 4 CPU threads and 16 GB of RAM, which will also be shared with Kafka and Airflow. The data is about 275 MB per quarter.

## Options considered

1. **Single container in local mode**: one container runs the Spark driver and the computation, using all its CPU cores.
2. **Standalone cluster**: one Spark master and one or more workers, each in its own container.
3. **Jupyter image with PySpark**: a notebook environment with Spark preinstalled.

## Decision

Option 1. A custom Docker image with Python, Java, PySpark and Delta Lake, with pinned versions, runs the jobs in local mode. The same image can also start Jupyter to explore the data.

## Reasons

- The data fits easily on one machine. A cluster would not make the jobs faster.
- While the first pipeline is being built, there are fewer things that can fail: an error comes from the job code or from Delta Lake, not from the network between nodes or from different library versions on each node.
- Local mode is the usual way to develop and test Spark jobs. In production, clusters are generally provided by a managed service.
- It leaves memory for Kafka and Airflow.
- Building our own image avoids depending on third-party images that can change or disappear.

## Consequences

- Cluster concepts (master, workers, executors spread over several machines) are not used at this stage.
- Moving to a standalone cluster later means adding master and worker services built from the same image and changing the master URL. The job code stays the same. This is planned once the orders pipeline runs end to end, in a new decision that will replace this one.
- Notebooks are only used for exploration. The pipeline logic lives in Python modules, so it can be versioned, tested and run by Airflow.
