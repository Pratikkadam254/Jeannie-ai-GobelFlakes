"""
Content extraction functions for various file types.
"""
import io
import pypdf
import docx
import pandas as pd
import email
from typing import Dict, Any, Tuple
import logging

from processing.ocr import mistral_ocr

logger = logging.getLogger(__name__)

def extract_text_from_pdf(content: bytes, filename: str = "document.pdf") -> Tuple[str, bool]:
    """
    Extracts text from a PDF, with a fallback to OCR.
    Returns the extracted text and a boolean indicating if OCR was used.
    """
    try:
        pdf_reader = pypdf.PdfReader(io.BytesIO(content))
        text = "".join(page.extract_text() for page in pdf_reader.pages)
        if not text.strip():
            logger.warning("PDF text extraction resulted in empty content. Falling back to OCR.")
            return mistral_ocr.ocr_document(content, filename), True

        # Simple check to see if OCR is needed (e.g., scanned document)
        if len(text.strip()) < 100:
            logger.info("Extracted text is very short. Attempting OCR as a fallback.")
            return mistral_ocr.ocr_document(content, filename), True
        logger.debug("Successfully extracted text from PDF without OCR.")
        return text, False
    except Exception as e:
        logger.error(f"Failed to parse PDF directly, falling back to OCR. Error: {e}", exc_info=True)
        # Fallback to OCR on any parsing error
        return mistral_ocr.ocr_document(content, filename), True

def extract_text_from_docx(content: bytes) -> str:
    """
    Extracts text from a DOCX file.
    """
    logger.debug("Extracting text from DOCX.")
    doc = docx.Document(io.BytesIO(content))
    return "\n".join([para.text for para in doc.paragraphs])

def extract_data_from_tabular(content: bytes) -> Dict[str, Any]:
    """
    Extracts data from a CSV or Excel file.
    Returns schema, rows, and a text representation.
    """
    try:
        # Assuming CSV for simplicity, pandas can handle Excel too with openpyxl
        logger.debug("Extracting data from tabular file.")
        df = pd.read_csv(io.BytesIO(content))
        schema = list(df.columns)
        rows = df.to_dict('records')
        text_representation = df.to_string()
        logger.debug(f"Successfully extracted {len(rows)} rows.")
        return {"schema": schema, "rows": rows, "text": text_representation}
    except Exception as e:
        logger.warning(f"Could not parse as tabular data. Treating as plain text. Error: {e}")
        # Fallback for malformed tabular data
        return {"schema": [], "rows": [], "text": content.decode('utf-8', errors='ignore')}

def extract_text_from_eml(content: bytes) -> str:
    """
    Extracts and cleans text from an EML (email) file.
    """
    try:
        logger.debug("Extracting text from EML file.")
        msg = email.message_from_bytes(content)
        text = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))

                if content_type == "text/plain" and "attachment" not in content_disposition:
                    text = part.get_payload(decode=True).decode(part.get_content_charset(), 'ignore')
                    break
        else:
            if msg.get_content_type() == "text/plain":
                text = msg.get_payload(decode=True).decode(msg.get_content_charset(), 'ignore')
        
        if not text:
             logger.warning("Could not find text/plain part in EML, might be HTML-only.")
        
        # Basic cleaning, can be improved based on n8n logic
        return " ".join(text.split())
    except Exception as e:
        logger.error(f"Error processing EML file: {e}", exc_info=True)
        return "" # Return empty string on failure

def get_extractor(mime_type: str):
    """
    Returns the appropriate extraction function based on MIME type.
    """
    if "pdf" in mime_type:
        return extract_text_from_pdf
    if "wordprocessingml" in mime_type:
        return extract_text_from_docx
    if "csv" in mime_type or "sheet" in mime_type:
        return extract_data_from_tabular
    if "message/rfc822" in mime_type: # Common for .eml
        return extract_text_from_eml
    # Default extractor for plain text
    return lambda content: content.decode('utf-8', errors='ignore')
