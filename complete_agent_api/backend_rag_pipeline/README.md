# RAG Pipeline (Clio to Supabase)

This RAG (Retrieval-Augmented Generation) pipeline processes documents sourced from Clio. It automatically fetches unprocessed files, extracts text content using various methods (including advanced Mistral OCR), generates embeddings, and stores this information in a Supabase database with PGVector support.

This service is designed to be a robust, standalone replacement for the previous n8n workflow, providing better logging, error handling, scalability, and a beautiful terminal interface.

## Recent Updates

- **✅ Complete Mistral OCR Integration**: Full 3-step OCR process with progress visualization
- **✅ Intelligent Document Filtering**: Automatic filtering of unsupported file types
- **✅ Robust Error Handling**: Proper fail-fast behavior with accurate success/failure counting
- **✅ Unicode Validation**: Comprehensive Unicode encoding validation that automatically marks documents with encoding issues as failed
- **✅ Text Sanitization**: Automatic removal of problematic characters
- **✅ Beautiful Terminal UI**: Rich console interface with step-by-step progress indicators
- **✅ Advanced Rate Limiting**: Comprehensive rate limiting and concurrency controls
- **✅ Enhanced Configuration**: Extensive environment variable options for fine-tuning
- **✅ Industry-Standard Chunk Dividers**: Advanced chunk boundary markers following LangChain best practices for improved embedding quality and retrieval accuracy
- **✅ Enhanced Markdown Processing**: Improved text normalization and tabular data rendering to GitHub-flavored Markdown
- **✅ XMEF File Detection**: Utility script to identify and manage .xmef files in the database
- **✅ Modular Processing Architecture**: Refactored processing pipeline with dedicated utilities for chunking, markdown conversion, and console UI

## Features

- **Clio Integration:** Fetches document tasks from a `master_documents` table and downloads the corresponding files from Clio's API.
- **Versatile File Processing:** Processes various document types including PDFs, DOCX, CSVs, and EMLs.
- **Advanced Mistral OCR Integration:** Implements the complete 3-step Mistral OCR process (upload → get URL → perform OCR) with beautiful terminal feedback and automatic fallback for PDFs with little extractable text.
- **Intelligent Document Filtering:** Automatically filters out unsupported file types (images, .eml, .xmef, .zip, .msg) to focus processing on relevant documents.
- **Automated Text Extraction & Chunking:** Extracts text content and intelligently splits it into manageable chunks with configurable overlap.
- **Industry-Standard Chunk Dividers:** Advanced chunk boundary markers following LangChain best practices to improve embedding model performance and retrieval accuracy with multiple divider styles (boundary, minimal, header).
- **Enhanced Markdown Processing:** Improved text normalization with dedicated utilities for converting tabular data to GitHub-flavored Markdown tables.
- **Unicode Validation & Sanitization:** Comprehensive Unicode encoding validation at multiple pipeline stages with automatic document rejection for encoding issues, plus sanitization of problematic characters.
- **Embedding Generation:** Creates embeddings using OpenAI's models (configurable via environment variables).
- **Vector Storage:** Stores content chunks and their embeddings in a Supabase database for efficient similarity search.
- **Robust Error Handling:** Comprehensive fail-fast error handling that properly marks documents as failed (`vectorized=false`) when any step in the pipeline fails.
- **Beautiful Terminal UI:** Rich console interface with step-by-step progress indicators, OCR process visualization, and detailed processing summaries (optional via `PRETTY_TERMINAL`).
- **Idempotent & Resilient:** Cleans up previous data for a given file before reprocessing and marks files as failed on error to prevent repeated processing loops.
- **Flexible Deployment:** Supports both continuous polling mode (for a long-running service) and a single-run mode (for cron jobs or scheduled tasks).
- **Advanced Rate Limiting:** Configurable rate limits and concurrency controls for all external APIs (Clio, Mistral OCR, OpenAI, Supabase).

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
    # Required: Core API Keys
    SUPABASE_URL=your_supabase_url_here
    SUPABASE_SERVICE_KEY=your_supabase_service_key_here
    EMBEDDING_API_KEY=your_openai_api_key_here
    CLIO_CLIENT_ID=your_clio_client_id_here
    CLIO_CLIENT_SECRET=your_clio_client_secret_here
    CLIO_REFRESH_TOKEN=your_clio_refresh_token_here
    MISTRAL_API_KEY=your_mistral_api_key_here

    # Optional: API Configuration
    EMBEDDING_BASE_URL=https://api.openai.com/v1
    EMBEDDING_MODEL_CHOICE=text-embedding-3-small
    CLIO_TOKEN_URL=https://app.clio.com/oauth/token

    # Pipeline Control
    RUN_MODE=continuous
    CHECK_INTERVAL=300
    LOG_LEVEL=INFO
    DOCUMENT_PROCESSING_LIMIT=10
    PRETTY_TERMINAL=true

    # Text Processing
    CHUNK_SIZE=1000
    CHUNK_OVERLAP_PERCENT=0.2
    ```

   Optional: batching and throttling knobs (tune based on your account limits):

   ```env
   # Clio download limits (default peak is ~50 RPM; stay under with headroom)
   CLIO_MAX_RPM=45
   CLIO_CONCURRENCY=1

   # Mistral OCR (varies by tier)
   MISTRAL_OCR_MAX_RPS=2
   MISTRAL_OCR_CONCURRENCY=2
   MISTRAL_OCR_MAX_PAGES_PER_DOC=1000
   MISTRAL_OCR_MAX_FILE_MB=50

   # OpenAI embeddings
   EMBEDDING_BATCH_SIZE=32
   EMBEDDING_CONCURRENCY=2
   EMBEDDING_RATE_RPM=180

   # Supabase inserts
   SUPABASE_INSERT_BATCH_SIZE=300
   SUPABASE_INSERT_CONCURRENCY=2

   # Pipeline-level parallelism
   PIPELINE_MAX_PARALLEL_DOCS=4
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

### Required Variables
-   `SUPABASE_URL`: Your Supabase project URL.
-   `SUPABASE_SERVICE_KEY`: Your Supabase service role key.
-   `EMBEDDING_API_KEY`: Your OpenAI API key.
-   `CLIO_CLIENT_ID`: Your Clio application client ID.
-   `CLIO_CLIENT_SECRET`: Your Clio application client secret.
-   `CLIO_REFRESH_TOKEN`: The refresh token for the Clio API to generate new access tokens.
-   `MISTRAL_API_KEY`: Your API key for the Mistral OCR service.

### Optional API Configuration
-   `EMBEDDING_BASE_URL`: The base URL for the OpenAI-compatible API (default: `https://api.openai.com/v1`).
-   `EMBEDDING_MODEL_CHOICE`: The embedding model to use (default: `text-embedding-3-small`).
-   `CLIO_TOKEN_URL`: The URL to Clio's token endpoint (default: `https://app.clio.com/oauth/token`).

### Pipeline Control
-   `RUN_MODE`: `continuous` or `single` (default: `continuous`).
-   `CHECK_INTERVAL`: The interval in seconds to wait between checks in `continuous` mode (default: `300`).
-   `LOG_LEVEL`: The logging level (default: `INFO`).
-   `DOCUMENT_PROCESSING_LIMIT`: The maximum number of documents to process in a single run (default: `30`).
-   `PRETTY_TERMINAL`: When `true`, enables a rich, step-by-step terminal UI with OCR progress visualization (default: `true`).

### Text Processing
-   `CHUNK_SIZE`: Target size for text chunks after Markdown normalization (default: `1000`).
-   `CHUNK_OVERLAP_PERCENT`: Overlap between consecutive chunks as a percentage of chunk size (default: `0.2` = 20%).

**Examples:**
- `CHUNK_SIZE=1000` + `CHUNK_OVERLAP_PERCENT=0.2` → 200 character overlap (20%)
- `CHUNK_SIZE=1500` + `CHUNK_OVERLAP_PERCENT=0.15` → 225 character overlap (15%)
- `CHUNK_SIZE=800` + `CHUNK_OVERLAP_PERCENT=0.25` → 200 character overlap (25%)

### Chunk Dividers (Industry Standard)
-   `ADD_CHUNK_DIVIDERS`: Enable/disable chunk dividers for improved context separation (default: `false`).
-   `CHUNK_DIVIDER_STYLE`: Divider style - `boundary` (recommended), `minimal`, `header`, or `none` (default: `boundary`).
-   `CHUNK_DIVIDER_TEXT`: Custom divider text for boundary style (default: `"---------- CHUNK BOUNDARY ----------"`).

**Chunk Divider Styles:**
- `boundary`: Clear boundary markers between overlap and new content (4.2% overhead)
- `minimal`: Simple dash dividers (`---`) with minimal visual impact (0.9% overhead)
- `header`: Structured headers with chunk metadata for debugging (8.0% overhead)
- `none`: No dividers (same as `ADD_CHUNK_DIVIDERS=false`)

### Database Connection Retry Settings
-   `DB_MAX_RETRIES`: Maximum retry attempts for general database operations (default: `3`).
-   `DB_BASE_DELAY`: Base delay in seconds for exponential backoff (default: `1.0`).
-   `DB_MAX_DELAY`: Maximum delay in seconds between retries (default: `60.0`).
-   `DB_CHUNK_RETRIES`: Maximum retry attempts for chunk operations (default: `5`).
-   `DB_CHUNK_BASE_DELAY`: Base delay for chunk operation retries (default: `2.0`).
-   `DB_CHUNK_MAX_DELAY`: Maximum delay for chunk operation retries (default: `60.0`).

### Advanced Rate Limiting & Performance
-   `CLIO_MAX_RPM`: Maximum requests per minute to Clio API (default: `45`).
-   `CLIO_CONCURRENCY`: Number of concurrent Clio downloads (default: `1`).
-   `MISTRAL_OCR_MAX_RPS`: Maximum requests per second to Mistral OCR (default: `2`).
-   `MISTRAL_OCR_CONCURRENCY`: Number of concurrent OCR operations (default: `2`).
-   `MISTRAL_OCR_MAX_PAGES_PER_DOC`: Maximum pages per document for OCR (default: `1000`).
-   `MISTRAL_OCR_MAX_FILE_MB`: Maximum file size in MB for OCR (default: `50`).
-   `EMBEDDING_BATCH_SIZE`: Batch size for embedding generation (default: `32`).
-   `EMBEDDING_CONCURRENCY`: Number of concurrent embedding operations (default: `2`).
-   `EMBEDDING_RATE_RPM`: Rate limit for embedding API calls (default: `180`).
-   `SUPABASE_INSERT_BATCH_SIZE`: Batch size for Supabase inserts (default: `300`).
-   `SUPABASE_INSERT_CONCURRENCY`: Number of concurrent Supabase operations (default: `2`).
-   `PIPELINE_MAX_PARALLEL_DOCS`: Maximum documents to process concurrently (default: `4`).

## How It Works

1.  **Initialization:** The `main.py` script starts, loads the configuration from environment variables, and initializes the database and API clients.
2.  **Smart Document Filtering:** The service queries the `master_documents` table for records that have not been vectorized (`vectorized IS NULL`) and automatically filters out unsupported file types:
    - Excludes images (`image/png`, `image/jpeg`, `image/gif`)
    - Excludes email files (`.eml`)
    - Excludes XMEF files (`.xmef`) 
    - Excludes archive files (`.zip`)
    - Excludes Outlook message files (`.msg`)
3.  **Processing Loop:** For each unprocessed document record:
    a.  **Cleanup:** Any existing data related to the file (`documents`, `document_rows`, etc.) is deleted to ensure a clean slate.
    b.  **Download:** The document content is downloaded from the Clio API using its unique ID.
    c.  **Extract:** The content is passed to an appropriate extractor function based on its MIME type (`pdf`, `docx`, `csv`, etc.).
    d.  **Advanced OCR Processing:** If a PDF contains little to no extractable text, it's automatically sent to the Mistral OCR service using the complete 3-step process:
        - **Step 1:** Upload file to Mistral API
        - **Step 2:** Retrieve file URL from Mistral
        - **Step 3:** Perform OCR extraction with progress visualization
    e.  **Unicode Validation:** All extracted text undergoes comprehensive Unicode encoding validation to detect problematic characters that would cause processing failures.
    f.  **Text Sanitization:** All extracted text is sanitized to remove null characters and control characters that cause database insertion errors.
    g.  **Markdown Normalize & Chunk & Embed:** The extracted content is converted to Markdown (tables rendered to GFM), then chunked into smaller pieces with overlap. Embeddings are generated for each chunk using the configured OpenAI model.
    h.  **Store:** The chunks, their embeddings, and associated metadata are stored in the `documents` vector table. For tabular data, rows are stored in `document_rows`.
    i.  **Robust Status Update:** The corresponding record in `master_documents` is updated to mark it as successfully processed (`vectorized = true`) or failed (`vectorized = false`). Any failure at any step results in proper error handling and status marking.
4.  **Repeat/Sleep:** In `continuous` mode, the service sleeps for the `CHECK_INTERVAL` before starting the process over. In `single` mode, it exits.

## Advanced Features

### Industry-Standard Chunk Dividers

The pipeline includes advanced chunk divider functionality following industry best practices from LangChain and modern RAG systems:

**Key Benefits:**
- **Improved Embedding Quality**: Clear boundaries help embedding models understand context
- **Better Retrieval Accuracy**: Explicit chunk boundaries improve semantic search
- **Enhanced Debugging**: Visual separation makes chunk inspection easier
- **Industry Compliance**: Follows established best practices

**Configuration:**
```bash
# Enable chunk dividers
ADD_CHUNK_DIVIDERS=true

# Choose divider style (boundary recommended for production)
CHUNK_DIVIDER_STYLE=boundary

# Optional: Custom divider text
CHUNK_DIVIDER_TEXT=--- CUSTOM BOUNDARY ---
```

**Divider Styles:**
- **Boundary** (Recommended): Clear boundary markers with ~4.2% overhead
- **Minimal**: Simple dash dividers with ~0.9% overhead  
- **Header**: Structured metadata headers with ~8.0% overhead
- **None**: Disable dividers (default behavior)

### Mistral OCR Integration

The pipeline includes a complete implementation of the Mistral OCR 3-step process:

1. **File Upload**: Documents are uploaded to `https://api.mistral.ai/v1/files` with proper MIME type detection
2. **URL Retrieval**: File URLs are obtained from `https://api.mistral.ai/v1/files/{id}/url`
3. **OCR Processing**: Text extraction is performed using `https://api.mistral.ai/v1/ocr` with the document URL

The OCR process includes:
- **Automatic Fallback**: PDFs with little or no extractable text automatically trigger OCR
- **Progress Visualization**: Real-time step-by-step progress indicators when `PRETTY_TERMINAL=true`
- **Error Handling**: Comprehensive error handling with detailed logging
- **Performance Metrics**: Processing time, file size, and extracted character counts

### Beautiful Terminal UI

When `PRETTY_TERMINAL=true`, the pipeline provides a rich console experience:

- **Step-by-Step Progress**: Visual indicators for each processing stage
- **OCR Process Visualization**: Real-time updates for the 3-step OCR process
- **Processing Summaries**: Detailed metrics including file sizes, processing times, and extraction results
- **Error Reporting**: Clear error messages with context
- **Chunk Previews**: Visual representation of text chunks with metadata

### Unicode Validation & Encoding Safety

The pipeline includes comprehensive Unicode validation at multiple stages to prevent encoding-related failures:

- **Multi-Stage Validation**: Unicode validation occurs at content download, text extraction, chunk creation, and OCR processing
- **Automatic Rejection**: Documents with problematic encoding are automatically marked as `vectorized=false` without attempting processing
- **Smart Thresholds**: Configurable thresholds for null characters, replacement characters, and control characters
- **Early Detection**: Encoding issues are detected as early as possible to prevent wasted processing time
- **Detailed Logging**: Clear logging messages indicate exactly what encoding issues were detected

**Validation Checks:**
- Null characters (`\x00`) that cause PostgreSQL insertion errors
- Excessive Unicode replacement characters (`\ufffd`) indicating encoding corruption
- Control characters that may cause processing issues
- UTF-8 encoding/decoding validation
- Binary vs text file type validation

### Database Connection Retry & Resilience

The pipeline includes robust database connection handling with automatic retry mechanisms:

- **Automatic Retry Logic**: All database operations are automatically retried on connection failures
- **Exponential Backoff**: Intelligent delay calculation with jitter to prevent thundering herd problems
- **Connection Recreation**: Database connections are automatically recreated after connection errors
- **Configurable Retry Parameters**: Separate retry settings for general operations vs. chunk operations
- **Smart Error Detection**: Distinguishes between retryable connection errors and non-retryable application errors

**Retry Configuration:**
- **General Operations**: 3 retries with 1.0s base delay, max 60s delay
- **Chunk Operations**: 5 retries with 2.0s base delay, max 60s delay (more critical operations)
- **Connection Recreation**: Automatic connection recreation on connection-specific errors
- **Error Classification**: Automatic detection of retryable vs. non-retryable errors

**Supported Error Types:**
- Connection forcibly closed by remote host
- Network timeouts and connection resets
- TLS/SSL handshake failures
- Socket connection errors
- Windows network errors (10054, 10060, 10061, 10065)

### Robust Error Handling

The pipeline implements comprehensive fail-fast error handling:

- **Critical Failure Detection**: Any failure in vector store insertion or status updates is treated as critical
- **Proper Status Marking**: Documents are correctly marked as `vectorized=false` when any step fails
- **Exception Propagation**: Failures properly propagate to the main loop for accurate success/failure counting
- **Text Sanitization**: Automatic removal of problematic characters that cause database errors

## Pipeline Workflow Diagram

### Visual Mermaid Diagram
**To see the full visual flowchart with shapes and colors, copy the code below and paste it into: https://mermaid.live/**

```mermaid
flowchart TD
    A[🚀 Start Pipeline] --> B[📋 Load Configuration]
    B --> C[🔌 Initialize Connections]
    C --> C1[Supabase Database]
    C --> C2[Clio API Client]
    C --> C3[OpenAI Embeddings]
    C1 --> D[📊 Query master_documents]
    C2 --> D
    C3 --> D
    
    D --> E{📄 Documents Found?}
    E -->|No| F[ℹ️ Log: No documents to process]
    E -->|Yes| G[📝 Log: Found N documents]
    
    G --> H[🔄 For Each Document]
    H --> I[🧹 Cleanup Existing Data]
    I --> I1[Delete from documents table]
    I --> I2[Delete from document_rows table] 
    I --> I3[Delete from document_metadata table]
    I1 --> J[⬇️ Download from Clio API]
    I2 --> J
    I3 --> J
    
    J --> K{📁 File Type Detection}
    K -->|PDF| L[📄 Extract PDF Text]
    K -->|DOCX| M[📝 Extract DOCX Text]
    K -->|CSV/Excel| N[📊 Extract Tabular Data]
    K -->|EML| O[📧 Extract Email Text]
    K -->|Other| P[📄 Extract Plain Text]
    
    L --> L1{🔍 OCR Needed?}
    L1 -->|Yes - Little/No Text| L2[🤖 Mistral OCR Processing]
    L1 -->|No - Text Found| L3[✅ Use Extracted Text]
    L2 --> Q[✂️ Text Chunking]
    L3 --> Q
    
    M --> Q
    O --> Q
    P --> Q
    
    N --> N1[💾 Store in document_metadata]
    N --> N2[💾 Store rows in document_rows]
    N --> N3[📄 Create text representation]
    N1 --> Q
    N2 --> Q
    N3 --> Q
    
    Q --> R{📝 Chunks Created?}
    R -->|No| S[⚠️ Mark as processed - no content]
    R -->|Yes| T[🧠 Generate Embeddings]
    
    T --> U[💾 Store in Vector Database]
    U --> U1[Insert chunks with embeddings]
    U --> U2[Insert metadata]
    U1 --> V[✅ Mark Document as Vectorized]
    U2 --> V
    
    S --> V
    V --> W[📊 Update master_documents status]
    
    H --> X{🔄 More Documents?}
    W --> X
    X -->|Yes| H
    X -->|No| Y{⚙️ Run Mode Check}
    
    Y -->|Single| Z[🏁 Exit Pipeline]
    Y -->|Continuous| AA[😴 Sleep for CHECK_INTERVAL]
    AA --> D
    
    F --> Y
    
    %% Error Handling
    J -.->|❌ Error| ERROR[🚨 Log Error & Mark Failed]
    K -.->|❌ Error| ERROR
    L -.->|❌ Error| ERROR
    L2 -.->|❌ Error| ERROR
    M -.->|❌ Error| ERROR
    N -.->|❌ Error| ERROR
    O -.->|❌ Error| ERROR
    T -.->|❌ Error| ERROR
    U -.->|❌ Error| ERROR
    ERROR --> ERROR1[❌ Set vectorized = false]
    ERROR1 --> X
    
    %% Styling
    classDef startEnd fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    classDef process fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    classDef decision fill:#fff3e0,stroke:#e65100,stroke-width:2px
    classDef database fill:#e8f5e8,stroke:#2e7d32,stroke-width:2px
    classDef error fill:#ffebee,stroke:#c62828,stroke-width:2px
    
    class A,Z startEnd
    class B,C,G,H,I,J,L,M,N,O,P,Q,T,U,V,W,AA process
    class E,K,L1,R,X,Y decision
    class C1,C2,C3,I1,I2,I3,N1,N2,U1,U2 database
    class ERROR,ERROR1 error
```

### ASCII Flow Diagram

```
┌─────────────────┐
│  🚀 START       │
│   PIPELINE      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 📋 Load Config  │
│ & Initialize    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│ 🔌 Supabase     │     │ 🔌 Clio API     │     │ 🔌 OpenAI       │
│   Database      │     │   Client        │     │   Embeddings    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
         │                        │                        │
         └────────────┬───────────────────────────────────┘
                      │
                      ▼
         ┌─────────────────────────┐
         │ 📊 Query master_docs    │
         │ LIMIT: ${LIMIT}         │
         └────────────┬────────────┘
                      │
                      ▼
                ◆─────────────◆
               ╱               ╲
              ╱  📄 Documents   ╲
             │     Found?        │
              ╲                 ╱
               ╲_______________╱
                      │
         ┌────────────┴────────────┐
         │ No                      │ Yes
         ▼                         ▼
┌─────────────────┐    ┌─────────────────┐
│ ℹ️  Log: No     │    │ 📝 Log: Found   │
│   documents     │    │   N documents   │
└─────────────────┘    └────────┬────────┘
         │                       │
         │                       ▼
         │              ┌─────────────────┐
         │              │ 🔄 FOR EACH     │◄────┐
         │              │   DOCUMENT      │     │
         │              └────────┬────────┘     │
         │                       │              │
         │                       ▼              │
         │              ┌─────────────────┐     │
         │              │ 🧹 Cleanup      │     │
         │              │   Existing Data │     │
         │              └────────┬────────┘     │
         │                       │              │
         │                       ▼              │
         │              ┌─────────────────┐     │
         │              │ ⬇️  Download     │     │
         │              │   from Clio     │     │
         │              └────────┬────────┘     │
         │                       │              │
         │                       ▼              │
         │                ◆─────────────◆      │
         │               ╱               ╲     │
         │              ╱  📁 File Type   ╲    │
         │             │    Detection     │    │
         │              ╲                 ╱    │
         │               ╲_______________╱     │
         │                       │             │
         │     ┌─────────┬────────┼────────┬────┴──────┐
         │     │ PDF     │ DOCX   │ CSV    │ EML │ Other
         │     ▼         ▼        ▼        ▼     ▼
         │ ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐ ┌─────┐
         │ │📄   │  │📝   │  │📊   │  │📧   │ │📄   │
         │ │PDF  │  │DOCX │  │CSV  │  │EML  │ │Plain│
         │ │Text │  │Text │  │Data │  │Text │ │Text │
         │ └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘ └──┬──┘
         │    │        │        │        │       │
         │    │        └────────┼────────┴───────┘
         │    ▼                 │
         │ ◆─────◆             │
         │╱ 🔍OCR ╲            │
         ││Needed?│            │
         │╲_______╱            │
         │    │                │
         │ Yes│   │No           │
         │    ▼   ▼             │
         │┌─────┐ ┌─────┐       │
         ││🤖OCR│ │✅Use│       │
         ││Text │ │Text │       │
         │└──┬──┘ └──┬──┘       │
         │   │       │          │
         │   └───────┼──────────┘
         │           ▼
         │  ┌─────────────────┐
         │  │ ✂️  Text        │
         │  │   Chunking      │
         │  └────────┬────────┘
         │           │
         │           ▼
         │     ◆─────────────◆
         │    ╱               ╲
         │   ╱  📝 Chunks      ╲
         │  │    Created?      │
         │   ╲                 ╱
         │    ╲_______________╱
         │           │
         │    ┌──────┴──────┐
         │    │ No          │ Yes
         │    ▼             ▼
         │┌─────────┐ ┌─────────────────┐
         ││⚠️ Mark  │ │ 🧠 Generate     │
         ││as Done  │ │   Embeddings    │
         │└────┬────┘ └────────┬────────┘
         │     │               │
         │     │               ▼
         │     │      ┌─────────────────┐
         │     │      │ 💾 Store in     │
         │     │      │ Vector Database │
         │     │      └────────┬────────┘
         │     │               │
         │     └───────────────┼───────────────┐
         │                     ▼               │
         │            ┌─────────────────┐      │
         │            │ ✅ Mark as      │      │
         │            │   Vectorized    │      │
         │            └────────┬────────┘      │
         │                     │               │
         │                     ▼               │
         │               ◆─────────────◆      │
         │              ╱               ╲     │
         │             ╱  🔄 More Docs?  ╲    │
         │            │                  │────┘
         │             ╲                 ╱
         │              ╲_______________╱
         │                     │ No
         │                     ▼
         └──────────────► ◆─────────────◆
                        ╱               ╲
                       ╱  ⚙️  Run Mode   ╲
                      │     Check?      │
                       ╲                 ╱
                        ╲_______________╱
                               │
                    ┌──────────┴──────────┐
                    │ Single              │ Continuous
                    ▼                     ▼
           ┌─────────────────┐   ┌─────────────────┐
           │ 🏁 EXIT         │   │ 😴 Sleep        │
           │   PIPELINE      │   │   CHECK_INTERVAL│
           └─────────────────┘   └────────┬────────┘
                                          │
                                          └─────┐
                                                │
                                                ▼
                                        (Back to Query)

Legend:
┌─────┐ = Process (Rectangle)
◆─────◆ = Decision (Diamond)  
───────► = Flow Direction
```

This diagram shows the complete flow of the RAG pipeline, including:

- **Initialization Phase**: Loading configuration and establishing connections
- **Document Discovery**: Querying for unprocessed documents with configurable limits
- **Processing Pipeline**: File type detection, content extraction, and OCR when needed
- **Vector Storage**: Chunking, embedding generation, and database storage
- **Error Handling**: Comprehensive error catching and status updates
- **Run Modes**: Both single-run and continuous operation modes

## Utility Scripts

### XMEF File Detection
The pipeline includes a utility script to identify and manage .xmef files in the database:

```bash
# Check for .xmef files in the database
python check_xmef.py
```

This script helps identify files that are automatically filtered out during processing, providing visibility into the document filtering system.

## Database Schema

The service relies on a specific database schema in Supabase:

-   **`master_documents`**: The source of truth table. It contains records pointing to documents in Clio that need to be ingested. The pipeline reads from this table and updates the `vectorized` status.
-   **`documents`**: The main vector store. It contains the text chunks, metadata, and the `embedding` vector.
-   **`document_metadata`**: Stores metadata for each processed file, such as title and schema for tabular data.
-   **`document_rows`**: Stores individual rows for tabular files (CSVs, Excel), linked to a record in `document_metadata`.

## Troubleshooting

### Common Issues

#### Unicode Encoding Errors (Windows)
If you encounter `UnicodeEncodeError: 'charmap' codec can't encode characters` on Windows:
```env
PRETTY_TERMINAL=false
```
This disables the rich terminal UI which uses Unicode characters that may not render properly on Windows terminals.

#### OCR API Errors
If Mistral OCR fails with 422 errors:
- Ensure your `MISTRAL_API_KEY` is valid and has sufficient credits
- Check that the file size is under the limit (default: 50MB)
- Verify the file format is supported (PDF, PNG, JPG, JPEG)

#### Database Connection Errors
If you see `[WinError 10054] An existing connection was forcibly closed by the remote host`:
- The pipeline now includes automatic retry logic with exponential backoff
- Connection errors are automatically detected and retried up to 3-5 times
- Database connections are automatically recreated after connection failures
- Check your network connection and Supabase service status
- Monitor the logs for retry attempts and connection recreation messages

#### Database Insertion Errors
If you see `unsupported Unicode escape sequence` errors:
- The pipeline now automatically sanitizes text to remove null characters
- This error should be resolved with the latest version

#### Unicode Encoding Issues
If documents are being marked as failed due to Unicode validation:
- Check the source documents for encoding corruption
- Look for log messages indicating specific Unicode issues (null characters, replacement characters, etc.)
- The pipeline automatically rejects documents with problematic encoding to prevent processing failures
- This is expected behavior for corrupted or improperly encoded documents

#### Rate Limiting
If you encounter rate limiting errors:
- Reduce `CLIO_MAX_RPM`, `MISTRAL_OCR_MAX_RPS`, or `EMBEDDING_RATE_RPM`
- Decrease concurrency settings (`CLIO_CONCURRENCY`, `MISTRAL_OCR_CONCURRENCY`, etc.)
- Increase `CHECK_INTERVAL` to reduce processing frequency

### Debug Mode
Enable detailed logging:
```env
LOG_LEVEL=DEBUG
```

### Performance Tuning
For better performance:
- Increase `DOCUMENT_PROCESSING_LIMIT` for batch processing
- Adjust `CHUNK_SIZE` and `CHUNK_OVERLAP_PERCENT` based on your content (e.g., `CHUNK_OVERLAP_PERCENT=0.1` for 10% overlap)
- Use `RUN_MODE=single` for cron jobs or scheduled tasks
- Enable chunk dividers for improved embedding quality: `ADD_CHUNK_DIVIDERS=true` and `CHUNK_DIVIDER_STYLE=boundary`

### Modular Architecture
The pipeline has been refactored into modular components for better maintainability:

- **`processing/chunk_utils.py`**: Industry-standard chunk divider functionality
- **`processing/markdown_utils.py`**: Enhanced Markdown processing and tabular data conversion
- **`console_ui.py`**: Beautiful terminal interface with Rich library
- **`check_xmef.py`**: Utility script for XMEF file detection and management

This modular design allows for easier testing, maintenance, and feature development while following industry best practices.
