import requests
import os
import logging
import base64
from django.conf import settings

logger = logging.getLogger(__name__)

def send_n8n_webhook(summary_text: str, audio_url: str, user_email: str, base_url: str = ""):
    """
    Sends a POST request to the configured n8n webhook URL.
    The n8n workflow should be configured to accept these fields and send the email.
    Includes the audio file as base64 data to allow n8n to handle it without direct access.
    """
    webhook_url = os.environ.get("N8N_WEBHOOK_URL", "")
    if not webhook_url or webhook_url == "your_n8n_webhook_url_here":
        logger.warning("N8N_WEBHOOK_URL not set in environment. Skipping email sending.")
        return False
        
    # Construct absolute audio link if base_url is provided
    absolute_audio_url = audio_url
    if base_url and audio_url.startswith('/'):
        absolute_audio_url = f"{base_url.rstrip('/')}{audio_url}"
        
    # Get base64 audio data
    audio_base64 = ""
    try:
        # Extract filename from URL (e.g., /media/summary_abc.mp3 -> summary_abc.mp3)
        if audio_url:
            filename = os.path.basename(audio_url)
            file_path = os.path.join(settings.MEDIA_ROOT, filename)
            
            if os.path.exists(file_path):
                with open(file_path, "rb") as audio_file:
                    audio_base64 = base64.b64encode(audio_file.read()).decode('utf-8')
            else:
                logger.warning(f"Audio file not found at {file_path}")
    except Exception as e:
        logger.error(f"Failed to read audio file for base64 encoding: {str(e)}")
        # We continue without the audio file rather than failing the whole thing
        
    payload = {
        "email": user_email,
        "summary": summary_text,
        "audio_link": absolute_audio_url,
        "audio_file": audio_base64
    }
    
    logger.info(f"Triggering n8n webhook for {user_email}")
    
    try:
        response = requests.post(webhook_url, json=payload, timeout=30)
        response.raise_for_status()
        logger.info(f"Successfully triggered n8n webhook for {user_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to trigger n8n webhook: {str(e)}")
        raise Exception(f"Failed to trigger n8n webhook: {str(e)}")
