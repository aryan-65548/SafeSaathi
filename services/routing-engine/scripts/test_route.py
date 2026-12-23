import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import networkx as nx
import osmnx as ox

from app.graph_loader import load_surat_graph
from app.risk_lookup import attach_risk_to_graph, load_risk_lookup
from app.routing import compute_costs

ORIGIN = (21.2055, 72.8311)   # Surat railway station area
DEST = (21.1340, 72.7768)     # Vesu / VR Mall area

def edge_min(G, u, v, attr):
    return min(d.get(attr, 0) for d in G.get_edge_data(u, v).values())

def run():
    G = load_surat_graph()
    risk_lookup = load_risk_lookup()
    attach_risk_to_graph(G, risk_lookup)

    orig_node = ox.distance.nearest_nodes(G, X=ORIGIN[1], Y=ORIGIN[0])
    dest_node = ox.distance.nearest_nodes(G, X=DEST[1], Y=DEST[0])

    for label, alpha, beta in [("fastest", 1.0, 0.0), ("balanced", 1.0, 50.0), ("safest", 1.0, 500.0)]:
        compute_costs(G, alpha=alpha, beta=beta)
        path = nx.shortest_path(G, orig_node, dest_node, weight="cost")
        total_length = sum(edge_min(G, path[i], path[i + 1], "length") for i in range(len(path) - 1))
        total_risk = sum(edge_min(G, path[i], path[i + 1], "risk") for i in range(len(path) - 1))
        print(f"{label:>9}: {len(path)} nodes, {total_length:.0f}m, total_risk={total_risk:.2f}")

if __name__ == "__main__":
    run()