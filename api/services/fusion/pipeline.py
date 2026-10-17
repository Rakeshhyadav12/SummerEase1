import logging
from typing import List, Dict

from .chunker import semantic_chunk
from .concept_extractor import extract_concepts
from .fusion_engine import fuse_concepts
from .dedup import deduplicate
from .unified_summary import generate_unified_summary

logger = logging.getLogger(__name__)

def run_cmkf(text_pdf: str, text_yt: str) -> str:
    """
    Orchestrates the CMKF-US 5-stage summarization pipeline.

    Inputs:
        text_pdf (str): Raw text extracted from the PDF file.
        text_yt (str): Raw transcript extracted from the YouTube video.
    Outputs:
        str: Cohesive unified summary of both sources.
    """
    has_pdf = bool(text_pdf and text_pdf.strip())
    has_yt = bool(text_yt and text_yt.strip())

    if not has_pdf and not has_yt:
        logger.error("CMKF Pipeline: Both PDF and YouTube inputs are empty.")
        raise ValueError("At least one text source (PDF or YouTube) must be provided.")

    logger.info("CMKF Pipeline: Starting CMKF-US summarization pipeline...")

    # Stage 1: Semantic Chunking
    chunks_pdf = []
    chunks_yt = []
    
    if has_pdf:
        logger.info("CMKF Pipeline Stage 1: Chunking PDF text...")
        chunks_pdf = semantic_chunk(text_pdf)
        # Cap chunks to prevent Free Tier rate limit timeouts (50+ minute waits)
        if len(chunks_pdf) > 10:
            logger.warning(f"Truncating {len(chunks_pdf)} PDF chunks to 10 to avoid rate limits.")
            chunks_pdf = chunks_pdf[:10]
        logger.info(f"CMKF Pipeline Stage 1: Generated {len(chunks_pdf)} PDF chunks.")
        
    if has_yt:
        logger.info("CMKF Pipeline Stage 1: Chunking YouTube transcript...")
        chunks_yt = semantic_chunk(text_yt)
        # Cap chunks to prevent Free Tier rate limit timeouts (50+ minute waits)
        if len(chunks_yt) > 10:
            logger.warning(f"Truncating {len(chunks_yt)} YouTube chunks to 10 to avoid rate limits.")
            chunks_yt = chunks_yt[:10]
        logger.info(f"CMKF Pipeline Stage 1: Generated {len(chunks_yt)} YouTube chunks.")

    # Stage 2: Concept Extraction
    cu_pdf = []
    cu_yt = []
    
    if has_pdf:
        logger.info("CMKF Pipeline Stage 2: Extracting concepts from PDF chunks...")
        for chunk in chunks_pdf:
            concepts = extract_concepts(chunk, "pdf")
            cu_pdf.extend(concepts)
        logger.info(f"CMKF Pipeline Stage 2: Extracted {len(cu_pdf)} concepts from PDF.")
        
    if has_yt:
        logger.info("CMKF Pipeline Stage 2: Extracting concepts from YouTube chunks...")
        for chunk in chunks_yt:
            concepts = extract_concepts(chunk, "yt")
            cu_yt.extend(concepts)
        logger.info(f"CMKF Pipeline Stage 2: Extracted {len(cu_yt)} concepts from YouTube.")

    # Stage 3: Cross-Modal Knowledge Fusion
    logger.info("CMKF Pipeline Stage 3: Fusing concepts...")
    fused_graph = fuse_concepts(cu_pdf, cu_yt)
    logger.info(f"CMKF Pipeline Stage 3: Graph constructed with {len(fused_graph)} nodes.")

    # Stage 4: Deduplication
    logger.info("CMKF Pipeline Stage 4: Deduplicating graph...")
    deduped_graph = deduplicate(fused_graph)
    logger.info(f"CMKF Pipeline Stage 4: Deduplication completed. Remaining nodes: {len(deduped_graph)}.")

    # Stage 5: Unified Summary Generation
    logger.info("CMKF Pipeline Stage 5: Generating final unified summary...")
    summary = generate_unified_summary(deduped_graph)
    logger.info("CMKF Pipeline Stage 5: Unified summary generation completed.")

    return summary
