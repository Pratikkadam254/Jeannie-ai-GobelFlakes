"""Client for interacting with the Clio Manage API."""
import time
import requests
import logging
from config import config

logger = logging.getLogger(__name__)

class ClioClient:
    """
    Manages communication with the Clio API, including OAuth2 token refresh.

    Handles token expiration and automatic refresh using the provided
    refresh token, making API interactions more resilient.
    """
    def __init__(self):
        """Initializes the ClioClient."""
        self.base_url = "https://app.clio.com/api/v4"
        self._access_token = None
        self._token_expires_at = 0

    def _refresh_access_token(self):
        """
        Refreshes the OAuth2 access token using the refresh token.

        Raises:
            Exception: If token refresh fails.
        """
        logger.info("Refreshing Clio access token...")
        payload = {
            "grant_type": "refresh_token",
            "refresh_token": config.CLIO_REFRESH_TOKEN,
            "client_id": config.CLIO_CLIENT_ID,
            "client_secret": config.CLIO_CLIENT_SECRET,
        }
        response = requests.post(config.CLIO_TOKEN_URL, data=payload)
        response.raise_for_status()
        data = response.json()
        self._access_token = data["access_token"]
        # Set expiry time a bit earlier to be safe
        self._token_expires_at = time.time() + data["expires_in"] - 60
        logger.info("Successfully refreshed Clio access token.")

    def _get_access_token(self) -> str:
        """
        Retrieves the current access token, refreshing it if necessary.

        Returns:
            The valid access token.
        """
        if not self._access_token or time.time() >= self._token_expires_at:
            self._refresh_access_token()
        return self._access_token

    def get_auth_headers(self) -> dict:
        """
        Returns the authorization headers for API requests.

        Returns:
            A dictionary containing the authorization header.
        """
        return {"Authorization": f"Bearer {self._get_access_token()}"}

    def download_document(self, document_id: str) -> bytes:
        """
        Downloads a document's content from Clio with timeout and retry logic.

        Args:
            document_id: The unique identifier for the Clio document.

        Returns:
            The raw byte content of the document.
        
        Raises:
            requests.exceptions.HTTPError: If the download request fails.
            requests.exceptions.Timeout: If the download times out.
            requests.exceptions.RequestException: For other network issues.
        """
        logger.info(f"Starting download of document {document_id} from Clio.")
        url = f"{self.base_url}/documents/{document_id}/download"
        
        # Retry configuration
        max_retries = 3
        base_delay = 1
        timeout = 300  # 5 minutes timeout for large files
        
        for attempt in range(max_retries):
            try:
                logger.debug(f"Download attempt {attempt + 1}/{max_retries} for document {document_id}")
                
                # Use stream=True for large files and add timeout
                response = requests.get(
                    url, 
                    headers=self.get_auth_headers(),
                    stream=True,
                    timeout=timeout
                )
                # Handle specific HTTP errors with better messaging
                if response.status_code == 404:
                    error_msg = f"Document {document_id} not found in Clio (404). Document may have been deleted or access revoked."
                    logger.error(error_msg)
                    raise requests.exceptions.HTTPError(error_msg, response=response)
                elif response.status_code == 403:
                    error_msg = f"Access denied for document {document_id} (403). Check permissions."
                    logger.error(error_msg)
                    raise requests.exceptions.HTTPError(error_msg, response=response)
                elif response.status_code >= 400:
                    error_msg = f"Client error {response.status_code} for document {document_id}: {response.reason}"
                    logger.error(error_msg)
                    raise requests.exceptions.HTTPError(error_msg, response=response)
                
                response.raise_for_status()
                
                # Download content with progress indication
                content_length = response.headers.get('content-length')
                if content_length:
                    total_size = int(content_length)
                    logger.info(f"Downloading {total_size:,} bytes for document {document_id}")
                else:
                    logger.info(f"Downloading document {document_id} (size unknown)")
                
                # Collect content
                content = b""
                downloaded = 0
                chunk_size = 8192  # 8KB chunks
                
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        content += chunk
                        downloaded += len(chunk)
                        
                        # Log progress for large files
                        if content_length and total_size > 1024 * 1024:  # > 1MB
                            progress = (downloaded / total_size) * 100
                            if downloaded % (chunk_size * 100) == 0:  # Log every ~800KB
                                logger.debug(f"Downloaded {progress:.1f}% ({downloaded:,}/{total_size:,} bytes)")
                
                logger.info(f"Successfully downloaded document {document_id} ({len(content):,} bytes)")
                return content
                
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout on attempt {attempt + 1} for document {document_id}")
                if attempt == max_retries - 1:
                    logger.error(f"Max retries exceeded. Download failed for document {document_id}")
                    raise
                time.sleep(base_delay * (2 ** attempt))  # Exponential backoff
                
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"Connection error on attempt {attempt + 1} for document {document_id}: {e}")
                if attempt == max_retries - 1:
                    logger.error(f"Max retries exceeded. Download failed for document {document_id}")
                    raise
                time.sleep(base_delay * (2 ** attempt))  # Exponential backoff
                
            except requests.exceptions.HTTPError as e:
                # Don't retry on client errors (4xx), but retry on server errors (5xx)
                if 400 <= response.status_code < 500:
                    logger.error(f"Client error {response.status_code} for document {document_id}: {e}")
                    raise
                else:
                    logger.warning(f"Server error on attempt {attempt + 1} for document {document_id}: {e}")
                    if attempt == max_retries - 1:
                        logger.error(f"Max retries exceeded. Download failed for document {document_id}")
                        raise
                    time.sleep(base_delay * (2 ** attempt))  # Exponential backoff
                    
            except Exception as e:
                logger.error(f"Unexpected error downloading document {document_id}: {e}")
                raise

clio_client = ClioClient()
