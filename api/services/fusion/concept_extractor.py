import os
import re
import json
import time
import logging
import google.generativeai as genai
from typing import List, Dict
from google.api_core.exceptions import ResourceExhausted

from api.services.summarizer import initialize_client

logger = logging.getLogger(__name__)

def generate_content_with_retry(model: genai.GenerativeModel, prompt: str, max_retries: int = 2, initial_backoff: float = 1.0) -> genai.types.GenerateContentResponse:
    """
    Calls model.generate_content with exponential backoff on ResourceExhausted.

    Inputs:
        model (GenerativeModel): The Gemini model instance.
        prompt (str): The prompt text to generate content for.
        max_retries (int): Maximum number of retry attempts.
        initial_backoff (float): Initial backoff duration in seconds.
    Outputs:
        GenerateContentResponse: The API response.
    """
    backoff = initial_backoff
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            # Add a safety sleep between consecutive requests
            time.sleep(1.0)
            return response
        except ResourceExhausted as e:
            if attempt == max_retries - 1:
                logger.error("Rate limit hit. Max retries reached.")
                raise e
            logger.warning(f"Rate limit hit. Retrying in {backoff} seconds (Attempt {attempt+1}/{max_retries})...")
            time.sleep(backoff)
            backoff *= 2.0
        except Exception as e:
            if attempt == max_retries - 1:
                logger.error(f"API call failed. Max retries reached. Error: {str(e)}")
                raise e
            logger.warning(f"API call failed: {str(e)}. Retrying in {backoff} seconds (Attempt {attempt+1}/{max_retries})...")
            time.sleep(backoff)
            backoff *= 2.0

def parse_json_defensively(text: str) -> List[Dict]:
    """
    Strips markdown code fences and parses JSON content defensively.

    Inputs:
        text (str): The raw response text from the LLM.
    Outputs:
        List[Dict]: The parsed JSON list of concepts.
    """
    cleaned = text.strip()
    
    # Check for markdown code fences and extract content
    if "```" in cleaned:
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
            
    # Try parsing the cleaned content
    return json.loads(cleaned)

def extract_concepts(chunk: Dict, source: str) -> List[Dict]:
    """
    Extracts concept units from a text chunk using the Gemini model.

    Inputs:
        chunk (Dict): A dictionary containing 'chunk_id' and 'text'.
        source (str): The source identifier, e.g., "pdf" or "yt".
    Outputs:
        List[Dict]: A list of concept unit dictionaries, each containing:
                    - concept_id (str)
                    - title (str)
                    - statement (str)
                    - importance (float)
                    - source (str)
                    - chunk_id (int)
    """
    chunk_id = chunk.get("chunk_id", 0)
    chunk_text = chunk.get("text", "").strip()
    
    if not chunk_text:
        return []

    # Initialize Gemini client
    initialize_client()
    
    prompt = f"""
You are an expert knowledge engineer. Extract a list of distinct concept units from the following text chunk.

Rules:
- Output a valid JSON list of concept objects.
- Each concept object must have the following keys:
  1. "title": A short name for the concept.
  2. "statement": A clear, single-sentence summary of the concept's key fact/information.
  3. "importance": A float between 0.0 and 1.0 representing the significance of this concept to the text.
- Do NOT use markdown formatting outside the JSON block. Do NOT include markdown headings, bold markers, or bullets in the keys or values.
- Return ONLY the raw JSON array of objects.

Text Chunk:
{chunk_text}
"""

    model = genai.GenerativeModel('gemini-flash-latest')
    
    # Try once
    try:
        response = generate_content_with_retry(model, prompt)
        concepts = parse_json_defensively(response.text)
    except Exception as e:
        logger.warning(f"First attempt to extract concepts failed: {str(e)}. Retrying once...")
        # Retry once
        try:
            response = generate_content_with_retry(model, prompt)
            concepts = parse_json_defensively(response.text)
        except Exception as retry_e:
            logger.error(f"Retry attempt to extract concepts failed: {str(retry_e)}. Falling back to default concept.")
            # Fallback to single low-importance concept unit
            concepts = [{
                "title": "General Context",
                "statement": chunk_text[:200] + ("..." if len(chunk_text) > 200 else ""),
                "importance": 0.3
            }]

    # Post-process list to add concept_id, source, and chunk_id
    processed_concepts = []
    if not isinstance(concepts, list):
        # If the LLM returned a single dictionary instead of a list, wrap it
        if isinstance(concepts, dict):
            concepts = [concepts]
        else:
            concepts = []

    for idx, item in enumerate(concepts):
        if not isinstance(item, dict):
            continue
            
        title = str(item.get("title", "Concept")).strip()
        statement = str(item.get("statement", "")).strip()
        
        # Ensure statement isn't empty
        if not statement:
            continue
            
        try:
            importance = float(item.get("importance", 0.5))
            importance = max(0.0, min(1.0, importance))
        except (ValueError, TypeError):
            importance = 0.5
            
        concept_id = f"concept_{source}_{chunk_id}_{idx}"
        
        processed_concepts.append({
            "concept_id": concept_id,
            "title": title,
            "statement": statement,
            "importance": importance,
            "source": source,
            "chunk_id": chunk_id
        })
        
    return processed_concepts
