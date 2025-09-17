# RAG Pipeline (Clio to Supabase)

This RAG (Retrieval-Augmented Generation) pipeline processes documents sourced from Clio. It automatically fetches unprocessed files, extracts text content using various methods (including Mistral OCR), generates embeddings, and stores this information in a Supabase database with PGVector support.

This service is designed to be a robust, standalone replacement for the previous n8n workflow, providing better logging, error handling, and scalability.

## Features

- **Clio Integration:** Fetches document tasks from a `master_documents` table and downloads the corresponding files from Clio's API.
- **Versatile File Processing:** Processes various document types including PDFs, DOCX, CSVs, and EMLs.
- **Advanced OCR:** Integrates with Mistral OCR to extract text from scanned documents or PDFs where text extraction is difficult.
- **Automated Text Extraction & Chunking:** Extracts text content and intelligently splits it into manageable chunks.
- **Embedding Generation:** Creates embeddings using OpenAI's models (configurable via environment variables).
- **Vector Storage:** Stores content chunks and their embeddings in a Supabase database for efficient similarity search.
- **Idempotent & Resilient:** Cleans up previous data for a given file before reprocessing and marks files as failed on error to prevent repeated processing loops.
- **Flexible Deployment:** Supports both continuous polling mode (for a long-running service) and a single-run mode (for cron jobs or scheduled tasks).

## Requirements

- Docker (recommended) or Python 3.11+
- Supabase account with a PGVector-enabled database
- Tables created from the `sql/` files (`master_documents`, `documents`, `document_metadata`, `document_rows`)
- OpenAI API key
- Clio API Credentials (`CLIENT_ID`, `CLIENT_SECRET`, `ACCESS_TOKEN`)
- Mistral OCR API Key

## Installation

### Docker Setup (Recommended)

1.  **Create a `.env` file** in this directory (`backend_rag_pipeline`). Copy the contents below and fill in your credentials.

    ```env
    SUPABASE_URL=your_supabase_url_here
    SUPABASE_SERVICE_KEY=your_supabase_service_key_here

    EMBEDDING_API_KEY=your_openai_api_key_here
    EMBEDDING_BASE_URL=https://api.openai.com/v1
    EMBEDDING_MODEL_CHOICE=text-embedding-3-small

    # See documentation for setting up the Clio refresh token
    CLIO_CLIENT_ID=your_clio_client_id_here
    CLIO_CLIENT_SECRET=your_clio_client_secret_here
    CLIO_REFRESH_TOKEN=your_clio_refresh_token_here
    CLIO_TOKEN_URL=https://app.clio.com/oauth/token # This is standard

    MISTRAL_API_KEY=your_mistral_api_key_here

    RUN_MODE=continuous
    CHECK_INTERVAL=300
    LOG_LEVEL=INFO
    ```

2.  **Build and run with Docker:**
    ```bash
    # Build the image
    docker build -t rag-pipeline-clio .

    # Run the container in detached mode
    docker run -d \
      --name rag-pipeline-clio \
      --env-file .env \
      rag-pipeline-clio
    ```

### Manual Installation (with venv)

1.  **Navigate to this directory:**
    ```bash
    cd complete_agent_api/backend_rag_pipeline
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    # Create the virtual environment
    python -m venv venv

    # Activate the virtual environment
    # On Windows:
    venv\Scripts\activate
    # On macOS/Linux:
    source venv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Set up environment variables:**
    Create a `.env` file as described in the Docker setup section above. The Python script will automatically load it.

## Usage

The pipeline's behavior is controlled by the `RUN_MODE` environment variable.

-   `RUN_MODE=continuous` (default): The service will run in an infinite loop, checking for new documents at the interval specified by `CHECK_INTERVAL`.
-   `RUN_MODE=single`: The service will perform one check for documents, process them, and then exit. This is ideal for use with cron jobs.

### With Docker (Recommended)

```bash
# Check if container is running
docker ps | grep rag-pipeline-clio

# View real-time logs
docker logs -f rag-pipeline-clio

# Stop the pipeline
docker stop rag-pipeline-clio

# Restart the pipeline (e.g., after config changes in .env)
docker restart rag-pipeline-clio

# Remove the container
docker rm rag-pipeline-clio
```

### Manual Usage

Ensure your virtual environment is activated and you are in the `backend_rag_pipeline` directory.

```bash
# The script will read the .env file and start based on your RUN_MODE
python main.py
```

## Configuration (Environment Variables)

All configuration is managed via the `.env` file.

-   `SUPABASE_URL`: Your Supabase project URL.
-   `SUPABASE_SERVICE_KEY`: Your Supabase service role key.
-   `EMBEDDING_API_KEY`: Your OpenAI API key.
-   `EMBEDDING_BASE_URL`: The base URL for the OpenAI-compatible API.
-   `EMBEDDING_MODEL_CHOICE`: The embedding model to use (e.g., `text-embedding-3-small`).
-   `CLIO_CLIENT_ID`: Your Clio application client ID.
-   `CLIO_CLIENT_SECRET`: Your Clio application client secret.
-   `CLIO_REFRESH_TOKEN`: The refresh token for the Clio API to generate new access tokens.
-   `CLIO_TOKEN_URL`: The URL to Clio's token endpoint.
-   `MISTRAL_API_KEY`: Your API key for the Mistral OCR service.
-   `RUN_MODE`: `continuous` or `single`.
-   `CHECK_INTERVAL`: The interval in seconds to wait between checks in `continuous` mode.
-   `LOG_LEVEL`: The logging level (e.g., `INFO`, `DEBUG`).

## How It Works

1.  **Initialization:** The `main.py` script starts, loads the configuration from environment variables, and initializes the database and API clients.
2.  **Fetch Tasks:** The service queries the `master_documents` table for records that have not been vectorized (`vectorized IS NULL`).
3.  **Processing Loop:** For each unprocessed document record:
    a.  **Cleanup:** Any existing data related to the file (`documents`, `document_rows`, etc.) is deleted to ensure a clean slate.
    b.  **Download:** The document content is downloaded from the Clio API using its unique ID.
    c.  **Extract:** The content is passed to an appropriate extractor function based on its MIME type (`pdf`, `docx`, `csv`, etc.).
    d.  **OCR (if needed):** If a PDF contains little to no extractable text, it's automatically sent to the Mistral OCR service.
    e.  **Chunk & Embed:** The extracted text is chunked into smaller pieces. Embeddings are generated for each chunk using the configured OpenAI model.
    f.  **Store:** The chunks, their embeddings, and associated metadata are stored in the `documents` vector table. For tabular data, rows are stored in `document_rows`.
    g.  **Update Status:** The corresponding record in `master_documents` is updated to mark it as successfully processed (`vectorized = true`) or failed (`vectorized = false`).
4.  **Repeat/Sleep:** In `continuous` mode, the service sleeps for the `CHECK_INTERVAL` before starting the process over. In `single` mode, it exits.

## Database Schema

The service relies on a specific database schema in Supabase:

-   **`master_documents`**: The source of truth table. It contains records pointing to documents in Clio that need to be ingested. The pipeline reads from this table and updates the `vectorized` status.
-   **`documents`**: The main vector store. It contains the text chunks, metadata, and the `embedding` vector.
-   **`document_metadata`**: Stores metadata for each processed file, such as title and schema for tabular data.
-   **`document_rows`**: Stores individual rows for tabular files (CSVs, Excel), linked to a record in `document_metadata`.
