import requests
import time
import logging
import os
from typing import Optional, Dict, Any
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

class Judge0Client:
    LANGUAGE_MAP = {
        'python': 71,
        'java': 62,
        'cpp': 53,
        'c': 49,
        'javascript': 63,
    }
    
    def __init__(self):
        self.api_key = os.environ.get('JUDGE0_API_KEY', '')
        self.api_url = os.environ.get('JUDGE0_API_URL', 'https://judge0-ce.p.rapidapi.com').rstrip('/')
        self.api_host = os.environ.get('JUDGE0_API_HOST', 'judge0-ce.p.rapidapi.com')
        self.timeout = 30
        self.max_retries = 3
        self.session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        session = requests.Session()
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST", "GET", "PUT"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        session.headers.update({
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.api_host,
            "Content-Type": "application/json"
        })
        return session
    
    def submit_code(
        self,
        source_code: str,
        language: str,
        stdin: Optional[str] = None,
        cpu_time_limit: Optional[float] = None,
        memory_limit: Optional[int] = None
    ) -> Dict[str, Any]:
        language_id = self.LANGUAGE_MAP.get(language.lower())
        if not language_id:
            raise ValueError(f"Unsupported language: {language}")
        
        payload = {
            "source_code": source_code,
            "language_id": language_id,
            "stdin": stdin,
        }
        
        if cpu_time_limit:
            payload["cpu_time_limit"] = cpu_time_limit
        if memory_limit:
            payload["memory_limit"] = memory_limit
        
        try:
            response = self.session.post(
                f"{self.api_url}/submissions",
                json=payload,
                timeout=self.timeout,
                params={"base64_encoded": "false", "wait": "false"}
            )
            response.raise_for_status()
            result = response.json()
            logger.info(f"Submission created: {result.get('token')}")
            return result
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to submit code: {e}")
            raise
    
    def get_submission(self, token: str) -> Dict[str, Any]:
        try:
            response = self.session.get(
                f"{self.api_url}/submissions/{token}",
                timeout=self.timeout,
                params={"base64_encoded": "false"}
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get submission {token}: {e}")
            raise
    
    def wait_for_submission(
        self,
        token: str,
        max_wait_time: int = 60,
        poll_interval: float = 0.5
    ) -> Dict[str, Any]:
        start_time = time.time()
        attempt = 0
        base_interval = poll_interval
        
        while time.time() - start_time < max_wait_time:
            result = self.get_submission(token)
            status_id = result.get('status', {}).get('id', 0)
            
            if status_id not in [1, 2]:
                logger.info(f"Submission {token} completed with status {result.get('status')}")
                return result
            
            wait_time = min(base_interval * (2 ** attempt) + (attempt * 0.1), 5)
            time.sleep(wait_time)
            attempt += 1
        
        raise TimeoutError(f"Submission {token} did not complete within {max_wait_time} seconds")

judge0_client = Judge0Client()