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
        Downloads a document's content from Clio.

        Args:
            document_id: The unique identifier for the Clio document.

        Returns:
            The raw byte content of the document.
        
        Raises:
            requests.exceptions.HTTPError: If the download request fails.
        """
        logger.debug(f"Downloading document {document_id} from Clio.")
        url = f"{self.base_url}/documents/{document_id}/download"
        response = requests.get(url, headers=self.get_auth_headers())
        response.raise_for_status()
        logger.debug(f"Successfully downloaded document {document_id}.")
        return response.content

clio_client = ClioClient()
