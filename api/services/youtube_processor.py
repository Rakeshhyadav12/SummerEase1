import re
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter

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
    """
    video_id = extract_video_id(url)
    
    try:
        # Fetch the transcript
        api = YouTubeTranscriptApi()
        transcript_data = api.list(video_id).find_transcript(['en']).fetch()
        
        # Format transcript into raw text
        snippets = [snippet.text for snippet in transcript_data]
        clean_text = " ".join(snippets).replace('\n', ' ').strip()
        
        return clean_text
    except Exception as e:
        raise Exception(f"Could not extract transcript: {str(e)}")
