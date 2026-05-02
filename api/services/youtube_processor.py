import re
from youtube_transcript_api import YouTubeTranscriptApi

def extract_video_id(url: str) -> str:
    pattern = r'(?:v=|\/)([0-9A-Za-z_-]{11})'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    raise ValueError("Invalid YouTube URL provided.")

def extract_transcript_from_youtube(url: str) -> str:
    video_id = extract_video_id(url)
    
    try:
        api = YouTubeTranscriptApi()
        try:
            # Try English variants first
            transcript_data = api.fetch(
                video_id, languages=['en', 'en-US', 'en-GB']
            )
        except Exception:
            # ✅ REAL fallback → get ANY available transcript
            transcript_list = api.list(video_id)
            transcript = next(iter(transcript_list))
            transcript_data = transcript.fetch()
        
        clean_text = " ".join([item.text for item in transcript_data]).strip()
        
        if not clean_text:
            raise ValueError("No transcript content extracted from video")
        
        return clean_text

    except Exception as e:
        raise Exception(f"Could not extract transcript: {str(e)}")