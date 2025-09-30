# RAG Pipeline control from env Guide

## Introduction

This guide provides a comprehensive overview of how to configure and control the RAG (Retrieval-Augmented Generation) pipeline using environment variables. By externalizing configuration, we can easily adapt the pipeline's behavior to different environments (development, staging, production) and resource constraints without modifying the source code.

This approach promotes flexibility, scalability, and maintainability. All settings related to rate limits, batch sizes, and parallelism are managed through a central `.env` file.

## Core Concepts

Understanding these concepts is key to effectively tuning the pipeline:

-   **Rate Limiting (RPM/RPS):** Controls how many requests are made to an external service per minute (RPM) or per second (RPS). This is crucial for staying within API usage limits and avoiding being blocked.
-   **Concurrency:** Defines how many parallel operations (e.g., network requests, processing tasks) can run simultaneously. Higher concurrency can improve throughput but also increases resource usage (CPU, memory, network).
-   **Batch Size:** Determines how many items (e.g., documents for embedding, rows for database insertion) are grouped together in a single operation. Larger batches are often more efficient but can consume more memory.
-   **Parallelism:** Refers to the number of high-level tasks (like processing entire documents) that can run at the same time.

## Configuration via `.env` file

All pipeline settings are managed through a `.env` file located in the root of the pipeline directory. To get started, you can copy an existing `example.env` file to a new file named `.env` and modify the values as needed.

```bash
cp example.env .env
```

The application will automatically load these variables on startup.

---

## Pipeline Control Parameters

### 1. General Pipeline Settings

These variables control the overall behavior and execution of the pipeline.

-   `RUN_MODE`: Determines the pipeline's execution mode.
    -   `single`: Runs the pipeline once and then exits.
    -   `continuous`: Runs the pipeline repeatedly at a set interval.
    -   *Default*: `single`
-   `CHECK_INTERVAL`: The time in seconds the pipeline waits before starting a new run in `continuous` mode.
    -   *Example*: `300` (for 5 minutes)
-   `LOG_LEVEL`: Sets the verbosity of application logs.
    -   *Options*: `DEBUG`, `INFO`, `WARNING`, `ERROR`
    -   *Default*: `INFO`
-   `DOCUMENT_PROCESSING_LIMIT`: The maximum number of new documents to process in a single pipeline run. This helps control resource usage and run duration.
    -   *Example*: `8`
-   `PRETTY_TERMINAL`: Enables or disables rich, formatted output in the console.
    -   *Options*: `true`, `false`
    -   *Default*: `true`

### 2. Text Chunking

These settings control how documents are split into smaller pieces before embedding.

-   `CHUNK_SIZE`: The maximum size (in characters or tokens, depending on the implementation) of each text chunk.
    -   *Example*: `1000`
-   `CHUNK_OVERLAP`: The number of characters or tokens that overlap between consecutive chunks. This helps maintain context.
    -   *Example*: `200`

### 3. Data Source Throttling (e.g., Clio API) -> But you have to do it for Salesforce , Google Drive 

Controls for fetching data from external APIs to avoid hitting rate limits.

-   `CLIO_MAX_RPM`: Maximum requests per minute allowed by the Clio API.
    -   *Purpose*: Prevents API rate-limiting errors.
    -   *Example*: `45`
-   `CLIO_CONCURRENCY`: The number of parallel download threads for fetching documents from Clio.
    -   *Purpose*: Speeds up data ingestion. Should be set carefully in conjunction with `CLIO_MAX_RPM`.
    -   *Example*: `1`

### 4. OCR Processing (e.g., Mistral)

Limits for the Optical Character Recognition (OCR) step, which is often resource-intensive.

-   `MISTRAL_OCR_MAX_RPS`: Maximum requests per second to the OCR service.
    -   *Example*: `2`
-   `MISTRAL_OCR_CONCURRENCY`: Number of documents to process with OCR in parallel.
    -   *Example*: `2`
-   `MISTRAL_OCR_MAX_PAGES_PER_DOC`: The maximum number of pages within a single document to send for OCR. Documents exceeding this limit may be skipped or truncated.
    -   *Example*: `1000`
-   `MISTRAL_OCR_MAX_FILE_MB`: The maximum file size (in megabytes) for a document to be eligible for OCR.
    -   *Example*: `50`

### 5. Embedding Generation (e.g., OpenAI)

Controls for the text embedding process, which involves calling an embedding model API.

-   `EMBEDDING_BATCH_SIZE`: The number of text chunks to send in a single request to the embedding API.
    -   *Purpose*: Improves efficiency by reducing the number of API calls.
    -   *Example*: `32`
-   `EMBEDDING_CONCURRENCY`: The number of parallel requests to the embedding API.
    -   *Example*: `2`
-   `EMBEDDING_RATE_RPM`: The maximum number of embedding requests to make per minute.
    -   *Example*: `180`

### 6. Database Insertion (e.g., Supabase)

Settings for writing processed data and embeddings to the vector database.

-   `SUPABASE_INSERT_BATCH_SIZE`: The number of document chunks (with embeddings) to insert into the database in a single transaction.
    -   *Purpose*: Bulk inserts are much more efficient than single-row inserts.
    -   *Example*: `300`
-   `SUPABASE_INSERT_CONCURRENCY`: The number of parallel database insertion operations.
    -   *Example*: `2`

### 7. Overall Pipeline Parallelism

This setting governs the highest level of parallelism in the pipeline.

-   `PIPELINE_MAX_PARALLEL_DOCS`: The maximum number of documents that can be processed concurrently through the entire pipeline (from download to insertion).
    -   *Purpose*: Acts as a master control for resource utilization. Setting this to `4` means that at any given time, a maximum of 4 documents are in flight.
    -   *Example*: `4`

## Best Practices for Tuning

-   **Start Conservatively:** Begin with lower values for concurrency and batch sizes, then gradually increase them while monitoring system performance (CPU, memory) and API error rates.
-   **Respect API Limits:** Always consult the documentation for the external services you use (e.g., OpenAI, Clio) and set your rate limits comfortably below the documented maximums to allow for a safety margin.
-   **Balance Throughput and Stability:** Higher parallelism can increase processing speed but may lead to instability or rate-limiting if not managed correctly. Find a balance that works for your infrastructure.
-   **Monitor Logs:** Pay close attention to logs for any rate-limiting errors, failed requests, or performance bottlenecks. Adjust your configuration based on these observations.
-   **Environment-Specific Configurations:** Use different `.env` files for different environments. Your local machine will have different constraints than a production server.
