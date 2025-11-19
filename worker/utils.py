"""
Utility functions for worker
"""

import logging
import sys
import requests
from typing import Optional


def setup_logging() -> logging.Logger:
    """
    Setup logging configuration
    """
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('/tmp/podcast-worker.log')
        ]
    )
    return logging.getLogger(__name__)


def update_job_status(
    job_id: str,
    status: str,
    progress: int,
    stage: str,
    callback_url: Optional[str] = None,
    **kwargs
):
    """
    Send job status update to backend via callback
    """
    if not callback_url:
        logging.info(f"Job {job_id}: {status} - {stage} ({progress}%)")
        return

    payload = {
        'jobId': job_id,
        'status': status,
        'progress': progress,
        'stage': stage,
        **kwargs
    }

    try:
        response = requests.post(
            callback_url,
            json=payload,
            timeout=10
        )
        response.raise_for_status()
        logging.debug(f"Status update sent: {status} - {stage}")
    except Exception as e:
        logging.warning(f"Failed to send status update: {e}")


def format_duration(seconds: float) -> str:
    """
    Format duration in human-readable format
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


def ensure_dir(path):
    """
    Ensure directory exists
    """
    from pathlib import Path
    Path(path).mkdir(parents=True, exist_ok=True)
