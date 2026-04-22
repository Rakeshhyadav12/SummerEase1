import requests
import os

def send_n8n_webhook(summary_text: str, audio_url: str, user_email: str):
    """
    Sends a POST request to the configured n8n webhook URL.
    The n8n workflow should be configured to accept these fields and send the email.
    """
    webhook_url = os.environ.get("N8N_WEBHOOK_URL", "")
    if not webhook_url or webhook_url == "your_n8n_webhook_url_here":
        print("Warning: N8N_WEBHOOK_URL not set in environment. Skipping email sending.")
        return False
        
    payload = {
        "email": user_email,
        "summary": summary_text,
        "audio_link": audio_url
    }
    
    try:
        response = requests.post(webhook_url, json=payload, timeout=10)
        response.raise_for_status()
        return True
    except Exception as e:
        raise Exception(f"Failed to trigger n8n webhook: {str(e)}")
