import logging
import numpy as np
from collections import defaultdict
from typing import List, Dict

from .embeddings import EmbeddingsModel
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

def deduplicate(graph: List[Dict]) -> List[Dict]:
    """
    Deduplicates nodes in the concept graph using Union-Find clustering.

    Inputs:
        graph (List[Dict]): The list of concept nodes in the graph.
    Outputs:
        List[Dict]: The deduplicated list of concept nodes with mapped edges.
    """
    if len(graph) <= 1:
        return graph

    # 1. Embed all node statements
    model = EmbeddingsModel.get_model()
    statements = [node["statement"] for node in graph]
    embs = model.encode(statements)

    # 2. Union-Find Initialization
    parent = {node["concept_id"]: node["concept_id"] for node in graph}

    def find(x: str) -> str:
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(x: str, y: str):
        root_x = find(x)
        root_y = find(y)
        if root_x != root_y:
            parent[root_x] = root_y

    # 3. Cluster similar nodes (similarity >= 0.85)
    for i in range(len(graph)):
        for j in range(i + 1, len(graph)):
            sim = cosine_similarity(embs[i].reshape(1, -1), embs[j].reshape(1, -1))[0][0]
            if sim >= 0.85:
                logger.info(f"Clustering similar nodes: '{graph[i]['title']}' and '{graph[j]['title']}' with similarity {sim:.4f}")
                union(graph[i]["concept_id"], graph[j]["concept_id"])

    # 4. Group nodes by cluster root
    clusters = defaultdict(list)
    for node in graph:
        root = find(node["concept_id"])
        clusters[root].append(node)

    # 5. Select one representative node per cluster
    kept_nodes = []
    id_mapping = {}

    for root, cluster_nodes in clusters.items():
        # Sort criteria: 
        # 1. source == "both" (True first)
        # 2. importance descending
        sorted_nodes = sorted(
            cluster_nodes,
            key=lambda x: (x.get("source") == "both", x.get("importance", 0.0)),
            reverse=True
        )
        representative = sorted_nodes[0]
        kept_nodes.append(representative)
        
        # Map all nodes in this cluster to the representative
        for node in cluster_nodes:
            id_mapping[node["concept_id"]] = representative["concept_id"]

    # 6. Update edges (related_ids)
    for node in kept_nodes:
        new_related = []
        for rid in node.get("related_ids", []):
            mapped_id = id_mapping.get(rid)
            if mapped_id and mapped_id != node["concept_id"]:
                new_related.append(mapped_id)
        # Remove duplicates while preserving order
        node["related_ids"] = list(dict.fromkeys(new_related))

    return kept_nodes
