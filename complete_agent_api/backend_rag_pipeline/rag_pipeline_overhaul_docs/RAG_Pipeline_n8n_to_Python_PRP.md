# RAG Pipeline: n8n Workflow to Python Service - Product Requirement Prompt (PRP)

## 1. Objective

The primary objective is to replace the existing n8n workflow, which handles document ingestion from Clio into a Supabase Vector Store, with a standalone, robust, and maintainable Python service. This new service will replicate the logic of the n8n workflow, be containerized with Docker, and deployed as part of the `complete_agent_api`.

This document outlines the requirements and design for this new Python-based RAG (Retrieval-Augmented Generation) pipeline.

## 2. Background

The current process is orchestrated via an n8n workflow (`supabase , clio to vector store embedding (master_document flow).json`). This workflow is responsible for:
-   Fetching new and updated documents from Clio.
-   Processing various file types (PDF, DOCX, CSV, EML, etc.).
-   Performing OCR on documents when necessary using Mistral AI.
-   Extracting and structuring content.
-   Generating embeddings using OpenAI.
-   Storing the processed data and embeddings in a Supabase database, which includes several related tables (`master_documents`, `documents`, `document_metadata`, `document_rows`).

The n8n workflow has proven the concept and logic, but a Python service will offer better error handling, logging, scalability, and integration with our existing infrastructure.

**(Placeholder for n8n workflow image - please add the image provided to this section)**

## 3. High-Level Architecture

The new RAG pipeline will be a Python service that runs periodically (e.g., as a cron job or a long-running container that sleeps between cycles).

The basic architecture will be:
1.  **Polling Mechanism**: The service will wake up at configurable intervals.
2.  **Fetch Documents**: It will query the `master_documents` table in Supabase to find documents that need to be processed (where `vectorized` is `NULL` or `false`).
3.  **Clio Integration**: For each document, it will use the Clio API to download the actual file content.
4.  **Content Processing**: It will have a modular content extraction pipeline to handle different MIME types, similar to the "Switch" node in the n8n workflow.
5.  **OCR with Mistral**: For PDFs and images requiring OCR, it will use the Mistral OCR API.
6.  **Data Structuring**: It will handle both unstructured text and tabular data (from CSVs/spreadsheets).
7.  **Embedding Generation**: It will use the configured OpenAI model to generate embeddings for text chunks.
8.  **Supabase Storage**: It will insert the data into the appropriate tables (`documents`, `document_metadata`, `document_rows`) and update the corresponding record in `master_documents` to mark it as `vectorized = true`.

## 4. Detailed Workflow Logic (Python Implementation)

The Python service will follow these steps, mirroring the n8n workflow:

### Step 1: Fetch Unprocessed Documents
-   Connect to the Supabase database.
-   Query the `public.master_documents` table.
-   `SELECT * FROM public.master_documents WHERE vectorized IS NULL AND raw_data IS NOT NULL LIMIT 30;`
    -   This mirrors the "Get 500 but no image types" node, but is simplified to just get unprocessed documents. We will add more sophisticated filtering later if needed.

### Step 2: Loop Through Documents and Process
-   For each document retrieved in Step 1, perform the following.

### Step 3: Clean Up Existing Data
-   Before processing, delete any stale data associated with this `file_id` to ensure idempotency.
    -   `DELETE FROM documents WHERE metadata->>'file_id' = :file_id;`
    -   `DELETE FROM document_rows WHERE dataset_id = :file_id;`
    -   `DELETE FROM document_metadata WHERE id = :file_id;`

### Step 4: Download Document from Clio
-   Extract the document ID from the `raw_data` field of the `master_documents` record.
-   Authenticate with the Clio API using environment variables (`CLIO_CLIENT_ID`, `CLIO_CLIENT_SECRET`, etc.). The n8n workflow shows an OAuth2 flow; the service should support a long-lived refresh token or a service account mechanism.
-   Download the document content.

### Step 5: Content Extraction and Processing (The "Switch" Logic)
-   Based on the `content_type` from the `raw_data`, route the file content to the appropriate processor.

    -   **PDFs (`application/pdf`)**:
        1.  First, attempt to extract text directly using a Python library like `pypdf`.
        2.  **OCR Fallback**: If the extracted text is minimal or gibberish (similar to the logic in the "Is OCR Needed?" and "Code1" nodes), use the **Mistral OCR API**.
        3.  The Mistral integration will require making a POST request to their API with the file and getting the markdown/text result. This requires `MISTRAL_API_KEY`.

    -   **DOCX (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`)**:
        1.  Use a library like `python-docx` to extract text.

    -   **Excel/CSV (`...spreadsheetml.sheet`, `text/csv`)**:
        1.  Use the `pandas` or `csv` library.
        2.  Insert document metadata into `document_metadata` with the table schema (column headers).
        3.  Insert each row into the `document_rows` table.
        4.  Create a text representation of the table for embedding (e.g., stringify rows).

    -   **EML (`.eml` files)**:
        1.  Replicate the logic from the "Code" node in the n8n workflow. Use Python's `email` library to parse the `.eml` file.
        2.  Extract the body, preferring plain text over HTML. Decode from `base64` or `quoted-printable` formats.
        3.  Extract structured data (Subject, Case Number, etc.) and format it.

    -   **Other Text/Document formats**:
        1.  Use standard text decoding.

### Step 6: Generate Embeddings and Store in Vector DB
-   For unstructured text extracted in the previous step:
    1.  Chunk the text using a recursive character text splitter.
    2.  Use the OpenAI API (configured via `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`, etc.) to generate embeddings for each chunk.
    3.  Prepare the metadata for each chunk (including `file_id`, `file_name`, and other fields from `master_documents.raw_data`).
    4.  Insert the content chunks, metadata, and embeddings into the `documents` table (our vector store).

### Step 7: Update Master Document Record
-   After successfully processing and embedding a document:
    -   `UPDATE public.master_documents SET vectorized = true, synced_at = NOW() WHERE id = :row_id;`
-   If processing fails after several retries:
    -   `UPDATE public.master_documents SET vectorized = false, synced_at = NOW() WHERE id = :row_id;`
    -   This marks it as a failed attempt, so the pipeline doesn't pick it up repeatedly.

## 5. Configuration (Environment Variables)

The service will be configured entirely through environment variables. The `.env` file and Docker configuration should include:

-   **Supabase Credentials**:
    -   `SUPABASE_URL`
    -   `SUPABASE_SERVICE_KEY`
-   **OpenAI/Embedding Service Credentials**:
    -   `EMBEDDING_API_KEY`
    -   `EMBEDDING_BASE_URL`
    -   `EMBEDDING_MODEL_CHOICE`
-   **Clio API Credentials**:
    -   `CLIO_CLIENT_ID`
    -   `CLIO_CLIENT_SECRET`
    -   `CLIO_ACCESS_TOKEN` (or refresh token, depending on auth strategy)
-   **Mistral OCR API Key**:
    -   `MISTRAL_API_KEY`
-   **Pipeline Configuration**:
    -   `RUN_MODE` (e.g., `continuous` or `single`)
    -   `CHECK_INTERVAL` (in seconds, for `continuous` mode)
    -   `LOG_LEVEL` (e.g., `INFO`, `DEBUG`)

## 6. New Project Structure for `backend_rag_pipeline`

The current structure is split between `Google_Drive` and `Local_Files`. This will be replaced with a single, cleaner structure for the new Clio pipeline.

```
complete_agent_api/
└── backend_rag_pipeline/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    ├── .env.example
    ├── main.py                # Entrypoint, handles run mode (continuous vs. single)
    ├── config.py              # Loads and validates environment variables
    ├── database.py            # Handles all Supabase connections and queries
    ├── clio_client.py         # Manages all interactions with the Clio API
    ├── processing/
    │   ├── __init__.py
    │   ├── pipeline.py        # Main processing orchestrator
    │   ├── extractors.py      # Functions for extracting content from different file types (PDF, DOCX, etc.)
    │   └── ocr.py             # Mistral OCR client
    └── tests/
        ├── ... (unit and integration tests)
```

## 7. Database Schema Reminder

The service must correctly interact with the four main tables:
1.  `master_documents`: The source of truth for documents coming from Clio. The pipeline reads from this and updates the `vectorized` status.
2.  `document_metadata`: Stores metadata for all files, including schema for tabular data.
3.  `document_rows`: Stores individual rows for tabular files, linked to `document_metadata`.
4.  `documents`: The main vector store, containing text chunks, metadata, and embeddings.

By following this PRP, the development team can build a Python service that is a direct, improved replacement for the n8n workflow, ready for containerization and deployment.
