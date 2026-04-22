from gtts import gTTS
import os
import uuid
from django.conf import settings

def generate_audio(text: str, language_code: str) -> str:
    """
    Generates an MP3 file using Google TTS and saves it to the media directory.
    Returns the relative URL to the audio file.
    """
    try:
        tts = gTTS(text=text, lang=language_code, slow=False)
        
        filename = f"summary_{uuid.uuid4().hex[:8]}.mp3"
        media_root = settings.MEDIA_ROOT
        
        # Ensure media directory exists
        if not os.path.exists(media_root):
            os.makedirs(media_root, exist_ok=True)
            
        file_path = os.path.join(media_root, filename)
        tts.save(file_path)
        
        # Return URL path
        return f"{settings.MEDIA_URL}{filename}"
    except Exception as e:
        raise Exception(f"Failed to generate TTS audio: {str(e)}")
