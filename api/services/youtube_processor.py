import re
from youtube_transcript_api import YouTubeTranscriptApi

def extract_video_id(url: str) -> str:
    """
    Extracts the YouTube video ID from various forms of YouTube URLs.
    """
    pattern = r'(?:v=|\/)([0-9A-Za-z_-]{11}).*'
    match = re.search(pattern, url)
    if match:
        return match.group(1)
    raise ValueError("Invalid YouTube URL provided.")

def extract_transcript_from_youtube(url: str) -> str:
    """
    Extracts the English transcript of a YouTube video as clean text.
    Falls back to any available transcript if English is not available.
    """
    video_id = extract_video_id(url)
    
    try:
        # Try to fetch English transcript first
        try:
            transcript_data = YouTubeTranscriptApi.get_transcript(video_id, languages=['en'])
        except Exception:
            # If English transcript is not available, get any available transcript
            transcript_data = YouTubeTranscriptApi.get_transcript(video_id)
        
        # Format transcript into raw text
        clean_text = " ".join([item['text'] for item in transcript_data]).strip()
        
        if not clean_text:
            raise ValueError("No transcript content extracted from video")
        
        return clean_text
    except Exception as e:
        raise Exception(f"Could not extract transcript: {str(e)}")