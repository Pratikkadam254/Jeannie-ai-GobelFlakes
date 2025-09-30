"""
Mistral OCR client for extracting text from documents.

Implements the 3-step Mistral OCR process:
1. Upload file to Mistral
2. Get file URL 
3. Perform OCR using the URL
"""
import requests
import time
import logging
from typing import Dict
from config import config

logger = logging.getLogger(__name__)

# Optional pretty console
if config.PRETTY_TERMINAL:
    from console_ui import ocr_step_update, ocr_summary
else:
    def ocr_step_update(step_num: int, status: str, details: str = ""):
        pass
    def ocr_summary(file_size: int, processing_time: float, extracted_chars: int, file_id: str = "", document_url: str = ""):
        pass

class MistralOCR:
    """
    A client to interact with the Mistral OCR API following the 3-step process:
    1. Upload file -> get file ID
    2. Get file URL using file ID  
    3. Perform OCR using the document URL
    """
    def __init__(self):
        self.upload_url = "https://api.mistral.ai/v1/files"
        self.ocr_url = "https://api.mistral.ai/v1/ocr"
        self.api_key = config.MISTRAL_API_KEY

        if not self.api_key:
            raise ValueError("MISTRAL_API_KEY environment variable is required")

    def get_auth_headers(self) -> Dict[str, str]:
        """
        Returns authorization headers for the Mistral API.
        """
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json"
        }

    def upload_file(self, file_content: bytes, filename: str = "document.pdf") -> str:
        """
        Step 1: Upload file to Mistral and return file ID.
        
        Args:
            file_content: The binary content of the file
            filename: Name of the file (for metadata)
            
        Returns:
            File ID from Mistral API
            
        Raises:
            requests.RequestException: If upload fails
        """
        logger.info(f"🔄 Step 1: Uploading file to Mistral ({len(file_content)} bytes)")
        ocr_step_update(1, "in_progress", f"Uploading {filename} ({len(file_content):,} bytes)")
        
        # Determine MIME type based on filename extension
        mime_type = 'application/pdf'
        if filename.lower().endswith('.pdf'):
            mime_type = 'application/pdf'
        elif filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            mime_type = 'image/jpeg' if filename.lower().endswith(('.jpg', '.jpeg')) else 'image/png'
        
        files = {
            'file': (filename, file_content, mime_type)
        }
        
        headers = self.get_auth_headers()
        # Remove Content-Type header to let requests set it with boundary for multipart
        headers.pop('Content-Type', None)
        
        # Add purpose parameter which might be required
        data = {
            'purpose': 'ocr'  # or 'assistants' - try different purposes
        }
        
        try:
            response = requests.post(
                self.upload_url,
                headers=headers,
                files=files,
                data=data,
                timeout=60
            )
            
            # Log the full request details for debugging
            logger.debug(f"Upload request URL: {self.upload_url}")
            logger.debug(f"Upload request headers: {headers}")
            logger.debug(f"Upload request data: {data}")
            logger.debug(f"File size: {len(file_content)} bytes")
            logger.debug(f"Filename: {filename}")
            logger.debug(f"MIME type: {mime_type}")
            
            # Log response details
            logger.debug(f"Response status: {response.status_code}")
            logger.debug(f"Response headers: {dict(response.headers)}")
            logger.debug(f"Response body: {response.text}")
            
            response.raise_for_status()
            
            result = response.json()
            file_id = result.get('id')
            
            if not file_id:
                raise ValueError(f"No file ID returned from upload. Response: {result}")
                
            logger.info(f"✅ File uploaded successfully. File ID: {file_id}")
            ocr_step_update(1, "completed", f"File uploaded - ID: {file_id}")
            return file_id
            
        except requests.RequestException as e:
            logger.error(f"❌ Failed to upload file to Mistral: {e}")
            ocr_step_update(1, "failed", f"Upload failed: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response status: {e.response.status_code}")
                logger.error(f"Response body: {e.response.text}")
                logger.error(f"Response headers: {dict(e.response.headers)}")
            raise

    def get_file_url(self, file_id: str) -> str:
        """
        Step 2: Get the file URL using the file ID.
        
        Args:
            file_id: The file ID returned from upload
            
        Returns:
            The URL to access the uploaded file
            
        Raises:
            requests.RequestException: If getting URL fails
        """
        logger.info(f"🔄 Step 2: Getting file URL for ID: {file_id}")
        ocr_step_update(2, "in_progress", f"Retrieving URL for file ID: {file_id}")
        
        url = f"{self.upload_url}/{file_id}/url"
        
        try:
            response = requests.get(
                url,
                headers=self.get_auth_headers(),
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            file_url = result.get('url')
            
            if not file_url:
                raise ValueError(f"No URL returned for file ID {file_id}. Response: {result}")
                
            logger.info("✅ File URL retrieved successfully")
            ocr_step_update(2, "completed", "File URL retrieved successfully")
            return file_url
            
        except requests.RequestException as e:
            logger.error(f"❌ Failed to get file URL from Mistral: {e}")
            ocr_step_update(2, "failed", f"URL retrieval failed: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response status: {e.response.status_code}")
                logger.error(f"Response body: {e.response.text}")
            raise

    def perform_ocr(self, document_url: str) -> str:
        """
        Step 3: Perform OCR using the document URL.
        
        Args:
            document_url: The URL of the uploaded document
            
        Returns:
            The extracted text in Markdown format
            
        Raises:
            requests.RequestException: If OCR fails
        """
        logger.info("🔄 Step 3: Performing OCR on document")
        ocr_step_update(3, "in_progress", "Extracting text with Mistral OCR")
        
        payload = {
            "model": "mistral-ocr-latest",
            "document": {
                "type": "document_url",
                "document_url": document_url
            },
            "include_image_base64": True
        }
        
        headers = self.get_auth_headers()
        headers["Content-Type"] = "application/json"
        
        try:
            response = requests.post(
                self.ocr_url,
                headers=headers,
                json=payload,
                timeout=120  # OCR can take longer
            )
            response.raise_for_status()
            
            result = response.json()
            
            # Extract the markdown content from the response
            # The exact structure may vary, but typically it's in 'content' or 'text'
            if 'content' in result:
                extracted_text = result['content']
            elif 'text' in result:
                extracted_text = result['text']
            elif 'choices' in result and len(result['choices']) > 0:
                # Some APIs return choices array
                extracted_text = result['choices'][0].get('message', {}).get('content', '')
            else:
                # Fallback: try to find any text content in the response
                extracted_text = str(result)
                logger.warning("Unexpected response format. Using full response as text.")
            
            if not extracted_text or not extracted_text.strip():
                raise ValueError(f"No text content extracted from OCR. Response: {result}")
            
            # Validate Unicode encoding of OCR-extracted text
            try:
                # Check for excessive null characters or replacement characters
                null_count = extracted_text.count('\x00')
                replacement_count = extracted_text.count('\ufffd')
                
                if null_count > 0:
                    logger.warning(f"OCR extracted text contains {null_count} null characters - will be sanitized")
                
                if replacement_count > len(extracted_text) * 0.05:  # More than 5% replacement chars
                    logger.warning(f"OCR extracted text contains {replacement_count} replacement characters ({replacement_count/len(extracted_text)*100:.1f}%) - may indicate encoding issues")
                
                # Try to encode/decode to validate Unicode
                extracted_text.encode('utf-8').decode('utf-8')
                
            except UnicodeError as e:
                error_msg = f"OCR extracted text has Unicode encoding issues: {e}"
                logger.error(f"❌ {error_msg}")
                ocr_step_update(3, "failed", f"Unicode encoding validation failed: {str(e)}")
                raise ValueError(error_msg)
                
            logger.info(f"✅ OCR completed successfully. Extracted {len(extracted_text)} characters")
            ocr_step_update(3, "completed", f"OCR complete - extracted {len(extracted_text):,} characters")
            return extracted_text.strip()
            
        except requests.RequestException as e:
            logger.error(f"❌ Failed to perform OCR: {e}")
            ocr_step_update(3, "failed", f"OCR failed: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response status: {e.response.status_code}")
                logger.error(f"Response body: {e.response.text}")
            raise

    def ocr_document(self, file_content: bytes, filename: str = "document.pdf") -> str:
        """
        Complete 3-step OCR process: upload -> get URL -> OCR.
        
        Args:
            file_content: The binary content of the file
            filename: Name of the file (for metadata)
            
        Returns:
            The extracted text in Markdown format
            
        Raises:
            Exception: If any step of the OCR process fails
        """
        start_time = time.time()
        file_id = ""
        document_url = ""
        
        try:
            # Step 1: Upload file
            file_id = self.upload_file(file_content, filename)
            
            # Small delay to ensure file is processed
            time.sleep(1)
            
            # Step 2: Get file URL
            document_url = self.get_file_url(file_id)
            
            # Step 3: Perform OCR
            extracted_text = self.perform_ocr(document_url)
            
            # Calculate processing time and show summary
            processing_time = time.time() - start_time
            ocr_summary(
                file_size=len(file_content),
                processing_time=processing_time,
                extracted_chars=len(extracted_text),
                file_id=file_id,
                document_url=document_url
            )
            
            logger.info("🎉 Complete OCR process finished successfully")
            return extracted_text
            
        except Exception as e:
            logger.error(f"❌ OCR process failed: {e}")
            raise

mistral_ocr = MistralOCR()
