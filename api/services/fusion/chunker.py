import re
import numpy as np
import nltk
from typing import List, Dict

from .embeddings import EmbeddingsModel
from sklearn.metrics.pairwise import cosine_similarity

def split_sentences(text: str) -> List[str]:
    """
    Splits text into sentences using NLTK's sent_tokenize, falling back to regex.

    Inputs:
        text (str): The raw text to segment into sentences.
    Outputs:
        List[str]: A list of segmented sentence strings.
    """
    try:
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt', quiet=True)
        return nltk.tokenize.sent_tokenize(text)
    except Exception:
        # Robust regex-based fallback
        return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]

def semantic_chunk(text: str) -> List[Dict]:
    """
    Segments input text into semantically cohesive chunks.

    Inputs:
        text (str): The raw input text to chunk.
    Outputs:
        List[Dict]: A list of dictionaries, where each dict has the form:
                    {"chunk_id": int, "text": str}
    """
    if not text or not text.strip():
        return []

    sentences = split_sentences(text)
    if not sentences:
        return []

    model = EmbeddingsModel.get_model()
    # Pre-compute sentence embeddings to optimize speed
    embeddings = model.encode(sentences)

    chunks = []
    current_sentences = []
    current_embeddings = []
    chunk_id = 0

    for idx, (sentence, emb) in enumerate(zip(sentences, embeddings)):
        words_in_sentence = len(sentence.split())
        
        if not current_sentences:
            current_sentences.append(sentence)
            current_embeddings.append(emb)
            continue
        
        # Calculate current chunk text length if this sentence is added
        current_chunk_text = " ".join(current_sentences)
        projected_word_count = len((current_chunk_text + " " + sentence).split())
        
        # Calculate similarity between current sentence and centroid of running chunk
        centroid = np.mean(current_embeddings, axis=0).reshape(1, -1)
        sim = cosine_similarity(emb.reshape(1, -1), centroid)[0][0]
        
        # Check boundary conditions
        if sim < 0.55 or projected_word_count > 500:
            # Emit current chunk
            chunks.append({
                "chunk_id": chunk_id,
                "text": current_chunk_text.strip()
            })
            chunk_id += 1
            # Start new chunk
            current_sentences = [sentence]
            current_embeddings = [emb]
        else:
            # Add to current chunk and update running state
            current_sentences.append(sentence)
            current_embeddings.append(emb)
            
    # Emit final chunk if it contains sentences
    if current_sentences:
        chunks.append({
            "chunk_id": chunk_id,
            "text": " ".join(current_sentences).strip()
        })

    return chunks
