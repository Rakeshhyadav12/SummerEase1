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
    Summarizes a single chunk of text in clean paragraph format.
    """
    prompt = f"""
Summarize the following text in clean paragraph format.

Rules:
- Do NOT use symbols like ###, *, -, bullet points
- Do NOT use headings
- Write in simple, clear paragraphs
- Keep it concise and readable

Text:
{chunk}
"""

    model = genai.GenerativeModel(
        'gemini-flash-latest',
        system_instruction="You are a professional content summarizer who writes clean paragraph summaries."
    )

    response = model.generate_content(prompt)
    return response.text.strip()

def summarize_text(text: str) -> str:
    """
    Handles chunking and summarizing a large piece of text.
    Combines chunk summaries into a final clean paragraph summary.
    """
    initialize_client()
    chunks = chunk_text(text)

    # Process each chunk
    chunk_summaries = []
    for chunk in chunks:
        summary = summarize_chunk(chunk)
        chunk_summaries.append(summary)

    # If only one chunk, return directly
    if len(chunk_summaries) == 1:
        return chunk_summaries[0]

    # Combine summaries
    combined_summary_text = "\n\n".join(chunk_summaries)

    # Final meta-summary (clean format)
    meta_prompt = f"""
Combine the following summaries into one final summary.

Rules:
- Do NOT use symbols like ###, *, -, bullet points
- Do NOT use headings
- Write in smooth, continuous paragraphs
- Keep it concise and readable

Summaries:
{combined_summary_text}
"""

    model = genai.GenerativeModel(
        'gemini-flash-latest',
        system_instruction="You are a professional summarizer who writes clean, human-like paragraph summaries."
    )

    response = model.generate_content(meta_prompt)

    return response.text.strip()