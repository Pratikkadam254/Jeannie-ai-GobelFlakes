"""Main entrypoint for the RAG pipeline service."""
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import config
from database import db
from processing.pipeline import pipeline

# Optional pretty console
if config.PRETTY_TERMINAL:
    from console_ui import banner, section, step, success, warn, docs_overview_table
else:
    def banner():
        pass
    def section(_msg: str):
        pass
    def step(_msg: str):
        pass
    def success(_msg: str):
        pass
    def warn(_msg: str):
        pass
    def docs_overview_table(_docs):
        pass

# Configure logging based on environment variable
logging.basicConfig(
    level=config.LOG_LEVEL.upper(),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Get a logger for this module
logger = logging.getLogger(__name__)

def process_single_document(doc_info):
    """
    Process a single document in a thread-safe manner.
    
    Args:
        doc_info: Tuple of (doc, idx, total_count) for processing
        
    Returns:
        Tuple of (success: bool, doc_name: str, doc_id: str, error: str or None)
    """
    doc, idx, total_count = doc_info
    doc_name = doc['raw_data'].get('name', 'unknown')
    doc_id = doc['raw_data'].get('id')
    
    try:
        step(f"[{idx}/{total_count}] Processing: {doc_name} ({doc_id})")
        pipeline.process_document(doc)
        logger.info(f"Successfully processed document {doc_name}")
        return True, doc_name, doc_id, None
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to process document {doc_name} ({doc_id}): {e}", exc_info=True)
        
        # Mark as failed but don't raise - let parallel processing continue
        try:
            master_row_id = doc.get("id")
            if master_row_id:
                db.set_document_vectorized_status(master_row_id, status=False)
        except Exception as status_error:
            logger.error(f"Failed to update status for failed document {doc_id}: {status_error}")
        
        return False, doc_name, doc_id, error_msg

def run_single_check():
    """Performs a single run of the document processing pipeline."""
    if config.PRETTY_TERMINAL:
        banner()
        section("Startup")
    logger.info("Starting single pipeline run...")
    step("Loading configuration and initializing services…")
    documents = db.get_unprocessed_documents()
    
    if not documents:
        logger.info("No new documents to process.")
        section("No Work")
        step("No documents found in master_documents with vectorized IS NULL")
        success("Nothing to do. Returning.")
        return

    section("Queue")
    logger.info(f"Found {len(documents)} documents to process.")
    step(f"Queued {len(documents)} document(s) for this run")
    docs_overview_table(documents)

    section("Processing")
    successful_count = 0
    failed_count = 0
    
    # Determine number of parallel workers
    max_workers = min(config.PIPELINE_MAX_PARALLEL_DOCS, len(documents))
    logger.info(f"Processing {len(documents)} documents with {max_workers} parallel workers")
    step(f"Using {max_workers} parallel workers for processing")
    
    # Prepare document info tuples for parallel processing
    doc_infos = [(doc, idx, len(documents)) for idx, doc in enumerate(documents, start=1)]
    
    try:
        # Process documents in parallel using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_doc = {executor.submit(process_single_document, doc_info): doc_info 
                           for doc_info in doc_infos}
            
            # Process completed tasks as they finish
            for future in as_completed(future_to_doc):
                try:
                    is_success, doc_name, doc_id, error = future.result()
                    if is_success:
                        successful_count += 1
                        logger.info(f"✅ Completed: {doc_name}")
                    else:
                        failed_count += 1
                        logger.error(f"❌ Failed: {doc_name} - {error}")
                except KeyboardInterrupt:
                    logger.warning("Process interrupted by user. Stopping processing.")
                    # Cancel remaining futures
                    for f in future_to_doc:
                        f.cancel()
                    break
                except Exception as e:
                    failed_count += 1
                    doc_info = future_to_doc[future]
                    doc_name = doc_info[0]['raw_data'].get('name', 'unknown')
                    logger.error(f"❌ Unexpected error processing {doc_name}: {e}", exc_info=True)
    
    except KeyboardInterrupt:
        logger.warning("Process interrupted by user during parallel processing setup.")
    except Exception as e:
        logger.error(f"Error in parallel processing setup: {e}", exc_info=True)
    
    # Summary
    logger.info(f"Processing complete. Success: {successful_count}, Failed: {failed_count}, Total: {len(documents)}")
    
    # Simple terminal summary (always shown)
    if not config.PRETTY_TERMINAL:
        print("\n=== PROCESSING SUMMARY ===")
        print(f"SUCCESS: {successful_count}")
        if failed_count > 0:
            print(f"FAILED: {failed_count}")
        print(f"TOTAL: {len(documents)}")
        print("========================\n")
    
    if config.PRETTY_TERMINAL:
        if failed_count > 0:
            warn(f"⚠️  {failed_count} document(s) failed to process")
        success(f"✅ {successful_count} document(s) processed successfully")

    section("Finish")
    success("Pipeline run finished.")


def run_continuous_loop():
    """Runs the document processing pipeline in a continuous loop."""
    if config.PRETTY_TERMINAL:
        banner()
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
