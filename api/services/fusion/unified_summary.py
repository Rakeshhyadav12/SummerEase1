import logging
import google.generativeai as genai
from typing import List, Dict

from api.services.summarizer import initialize_client

logger = logging.getLogger(__name__)

def order_concepts_by_flow(graph: List[Dict]) -> List[Dict]:
    """
    Sorts and groups concepts using a DFS traversal based on importance and relations.

    Inputs:
        graph (List[Dict]): Deduplicated concept nodes in the graph.
    Outputs:
        List[Dict]: Ordered concept nodes for narrative flow.
    """
    visited = set()
    ordered_nodes = []
    
    # Map nodes by concept_id for quick lookup
    node_map = {node["concept_id"]: node for node in graph}
    # Sort nodes by importance descending
    sorted_nodes = sorted(graph, key=lambda x: x.get("importance", 0.0), reverse=True)
    
    def dfs(node_id: str):
        if node_id in visited:
            return
        visited.add(node_id)
        node = node_map[node_id]
        ordered_nodes.append(node)
        
        # Get unvisited related neighbors
        neighbors = []
        for rid in node.get("related_ids", []):
            if rid in node_map and rid not in visited:
                neighbors.append(node_map[rid])
                
        # Sort unvisited neighbors by importance descending
        neighbors.sort(key=lambda x: x.get("importance", 0.0), reverse=True)
        
        for neighbor in neighbors:
            dfs(neighbor["concept_id"])
            
    for node in sorted_nodes:
        if node["concept_id"] not in visited:
            dfs(node["concept_id"])
            
    return ordered_nodes

def generate_unified_summary(graph: List[Dict]) -> str:
    """
    Generates a unified paragraph summary from the concept graph.

    Inputs:
        graph (List[Dict]): The concept graph nodes.
    Outputs:
        str: The unified, cohesive summary in clean paragraphs.
    """
    if not graph:
        return "No concepts available to summarize."
        
    ordered_concepts = order_concepts_by_flow(graph)
    
    # Format concepts as structured input for the LLM prompt
    formatted_concepts = ""
    for idx, node in enumerate(ordered_concepts):
        source_tag = node.get("source", "unknown")
        formatted_concepts += f"{idx + 1}. [Source: {source_tag}] Title: {node['title']}\n   Fact: {node['statement']}\n\n"
        
    prompt = f"""
Using only the following concept list (with source tags), write one coherent unified summary in clean paragraph format.
Do not introduce facts not present in the list.
When a concept is tagged 'both', make clear both sources confirm it (e.g. using phrases like 'both sources confirm', 'as validated by both sources', or 'cross-referencing both').

Rules:
- Do NOT use symbols like ###, *, -, bullet points
- Do NOT use headings
- Write in smooth, continuous paragraphs
- Keep it concise, readable, and factual to the provided list

Concept List:
{formatted_concepts}

Unified Summary:
"""

    from .concept_extractor import generate_content_with_retry

    initialize_client()
    model = genai.GenerativeModel(
        'gemini-flash-latest',
        system_instruction="You are a professional content summarizer who writes clean, human-like paragraph summaries by fusing multiple sources."
    )
    
    try:
        response = generate_content_with_retry(model, prompt)
        return response.text.strip()
    except Exception as e:
        logger.error(f"Failed to generate unified summary: {str(e)}. Returning fallback summary.")
        # Fallback to concatenating the statements into a simple paragraph
        fallback_text = " ".join([node.get('statement', '') for node in ordered_concepts if node.get('statement')])
        if not fallback_text:
            return "Failed to generate summary due to API limits."
        return fallback_text
