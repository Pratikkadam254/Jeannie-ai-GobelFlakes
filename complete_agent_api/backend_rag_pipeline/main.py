"""Main entrypoint for the RAG pipeline service."""
import time
import logging
from config import config
from database import db
from processing.pipeline import pipeline

# Configure logging based on environment variable
logging.basicConfig(
    level=config.LOG_LEVEL.upper(),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Get a logger for this module
logger = logging.getLogger(__name__)

def run_single_check():
    """Performs a single run of the document processing pipeline."""
    logger.info("Starting single pipeline run...")
    documents = db.get_unprocessed_documents()
    logger.info(f"Found {len(documents)} documents to process.")

    for doc in documents:
        pipeline.process_document(doc)

    logger.info("Pipeline run finished.")

def run_continuous_loop():
    """Runs the document processing pipeline in a continuous loop."""
    logger.info(f"Starting continuous pipeline mode. Check interval: {config.CHECK_INTERVAL} seconds.")
    while True:
        run_single_check()
        logger.info(f"Sleeping for {config.CHECK_INTERVAL} seconds...")
        time.sleep(config.CHECK_INTERVAL)

if __name__ == "__main__":
    try:
        if config.RUN_MODE == "single":
            run_single_check()
        else:
            run_continuous_loop()
    except Exception as e:
        logger.critical("An unhandled exception occurred. Exiting.", exc_info=True)
        exit(1)
