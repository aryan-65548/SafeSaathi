import os

import osmnx as ox

GRAPH_CACHE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "surat_drive.graphml")

def load_surat_graph():
    if os.path.exists(GRAPH_CACHE_PATH):
        print(f"Loading cached graph from {GRAPH_CACHE_PATH}")
        G = ox.load_graphml(GRAPH_CACHE_PATH)
    else:
        print("No cache found — downloading Surat road network from OSM...")
        G = ox.graph_from_place("Surat, Gujarat, India", network_type="drive")
        os.makedirs(os.path.dirname(GRAPH_CACHE_PATH), exist_ok=True)
        ox.save_graphml(G, GRAPH_CACHE_PATH)
        print(f"Cached graph to {GRAPH_CACHE_PATH}")
    return G