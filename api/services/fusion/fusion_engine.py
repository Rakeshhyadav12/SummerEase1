import logging
import numpy as np
import google.generativeai as genai
from typing import List, Dict

from .embeddings import EmbeddingsModel
from sklearn.metrics.pairwise import cosine_similarity
from api.services.summarizer import initialize_client

logger = logging.getLogger(__name__)

from .concept_extractor import generate_content_with_retry

def synthesize_statement(pdf_statement: str, yt_statement: str) -> str:
    """
    Uses the LLM to synthesize a single merged statement from PDF and YT statements.

    Inputs:
        pdf_statement (str): Fact from PDF concept.
        yt_statement (str): Fact from YouTube concept.
    Outputs:
        str: Synthesized single-sentence statement combining both facts.
    """
    initialize_client()
    prompt = f"""
You are an expert knowledge editor. Combine the following two statements into a single, coherent, facts-preserving statement.
Keep it concise, clear, and write it in a single sentence.
Do NOT use markdown bolding, headings, or bullets.

Statement 1: {pdf_statement}
Statement 2: {yt_statement}

Merged Statement:
"""
    model = genai.GenerativeModel('gemini-flash-latest')
    try:
        response = generate_content_with_retry(model, prompt)
        return response.text.strip()
    except Exception as e:
        logger.error(f"Failed to synthesize statements: {str(e)}. Falling back to direct combination.")
        return f"{pdf_statement} (Confirmed by secondary source: {yt_statement})"

def fuse_concepts(cu_pdf: List[Dict], cu_yt: List[Dict]) -> List[Dict]:
    """
    Fuses concepts from PDF and YouTube transcript sources.

    Inputs:
        cu_pdf (List[Dict]): Concept list from the PDF source.
        cu_yt (List[Dict]): Concept list from the YouTube source.
    Outputs:
        List[Dict]: The Fused Concept Graph (list of nodes with related_ids edges).
    """
    # Handle single-source fallback cases
    if not cu_pdf and not cu_yt:
        return []
    
    nodes = []
    
    if cu_pdf and cu_yt:
        # Cross-modal fusion mode
        # 1. Embed every concept's statement
        model = EmbeddingsModel.get_model()
        
        pdf_statements = [c["statement"] for c in cu_pdf]
        yt_statements = [c["statement"] for c in cu_yt]
        
        pdf_embs = model.encode(pdf_statements)
        yt_embs = model.encode(yt_statements)
        
        merged_yt_ids = set()
        
        # 2. For each PDF concept, find its best-matching YouTube concept
        for i, pdf_c in enumerate(cu_pdf):
            pdf_emb = pdf_embs[i].reshape(1, -1)
            
            best_idx = -1
            best_sim = -1.0
            
            for j, yt_c in enumerate(cu_yt):
                # Ensure we only match with YT concepts that aren't already merged
                if yt_c["concept_id"] in merged_yt_ids:
                    continue
                
                yt_emb = yt_embs[j].reshape(1, -1)
                sim = cosine_similarity(pdf_emb, yt_emb)[0][0]
                if sim > best_sim:
                    best_sim = sim
                    best_idx = j
            
            # Merge condition
            if best_idx != -1 and best_sim >= 0.75:
                yt_c = cu_yt[best_idx]
                merged_yt_ids.add(yt_c["concept_id"])
                
                logger.info(f"Merging PDF concept '{pdf_c['title']}' and YT concept '{yt_c['title']}' with similarity {best_sim:.4f}")
                
                synthesized = synthesize_statement(pdf_c["statement"], yt_c["statement"])
                
                nodes.append({
                    "concept_id": f"fused_{pdf_c['concept_id']}_{yt_c['concept_id']}",
                    "title": f"{pdf_c['title']} / {yt_c['title']}",
                    "statement": synthesized,
                    "importance": max(pdf_c["importance"], yt_c["importance"]),
                    "source": "both",
                    "related_ids": []
                })
            else:
                # No match >= 0.75, keep as pdf_only
                nodes.append({
                    "concept_id": pdf_c["concept_id"],
                    "title": pdf_c["title"],
                    "statement": pdf_c["statement"],
                    "importance": pdf_c["importance"],
                    "source": "pdf_only",
                    "related_ids": []
                })
                
        # 3. Add unmatched YouTube concepts
        for j, yt_c in enumerate(cu_yt):
            if yt_c["concept_id"] not in merged_yt_ids:
                nodes.append({
                    "concept_id": yt_c["concept_id"],
                    "title": yt_c["title"],
                    "statement": yt_c["statement"],
                    "importance": yt_c["importance"],
                    "source": "yt_only",
                    "related_ids": []
                })
                
    else:
        # Single-source fallback
        source_concepts = cu_pdf if cu_pdf else cu_yt
        source_tag = "pdf_only" if cu_pdf else "yt_only"
        
        for c in source_concepts:
            nodes.append({
                "concept_id": c["concept_id"],
                "title": c["title"],
                "statement": c["statement"],
                "importance": c["importance"],
                "source": source_tag,
                "related_ids": []
            })
            
    # 4. Build related_ids edges (similarity >= 0.6)
    if len(nodes) > 1:
        model = EmbeddingsModel.get_model()
        statements = [node["statement"] for node in nodes]
        embs = model.encode(statements)
        
        for i in range(len(nodes)):
            for j in range(len(nodes)):
                if i == j:
                    continue
                
                sim = cosine_similarity(embs[i].reshape(1, -1), embs[j].reshape(1, -1))[0][0]
                if sim >= 0.6:
                    nodes[i]["related_ids"].append(nodes[j]["concept_id"])
                    
    return nodes
