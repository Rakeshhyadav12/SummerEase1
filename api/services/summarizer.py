import os
import google.generativeai as genai

# Initialize Gemini client. Requires GEMINI_API_KEY environment variable set.
def initialize_client():
    genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))

def chunk_text(text: str, chunk_size=3000) -> list:
    """
    Splits text into chunks by word count approximately to avoid hitting token limits.
    """
    words = text.split()
    return [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]

def summarize_chunk(chunk: str) -> str:
    """
    Summarizes a single chunk of text.
    """
    prompt = f"Please summarize the following text, focusing on key insights and providing some bullet points:\n\n{chunk}"
    
    # We use gemini-1.5-flash as it is extremely fast and capable
    model = genai.GenerativeModel(
        'gemini-flash-latest', 
        system_instruction="You are a professional content summarizer."
    )
    
    response = model.generate_content(prompt)
    return response.text.strip()

def summarize_text(text: str) -> str:
    """
    Handles chunking and summarizing a large piece of text.
    Combines chunk summaries into a final summary if needed.
    """
    initialize_client()
    chunks = chunk_text(text)
    
    # Process each chunk
    chunk_summaries = []
    for chunk in chunks:
        summary = summarize_chunk(chunk)
        chunk_summaries.append(summary)
        
    # If there's only one chunk, return its summary.
    if len(chunk_summaries) == 1:
        return chunk_summaries[0]
        
    # Else, we have multiple chunks and might want a final meta-summary.
    combined_summary_text = "\n\n".join([f"Part {i+1} summary:\n{s}" for i, s in enumerate(chunk_summaries)])
    
    # Meta-summary prompt
    meta_prompt = f"Here are summaries of different parts of a large document. Please combine them into one concise final summary with bullet points and key insights:\n\n{combined_summary_text}"
    
    model = genai.GenerativeModel(
        'gemini-flash-latest', 
        system_instruction="You are a professional content summarizer who merges multiple summaries."
    )
    response = model.generate_content(meta_prompt)
    
    return response.text.strip()
