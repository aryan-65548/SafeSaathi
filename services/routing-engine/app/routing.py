def make_weight_fn(alpha=1.0, beta=0.0):
    """
    Returns a pure (non-mutating) weight function usable as the `weight=`
    argument to networkx shortest-path functions on a MultiDiGraph.

    Doesn't touch the graph's edge data at all, so it's safe to call
    concurrently with different alpha/beta against the same shared graph —
    unlike mutating a "cost" attribute in place.
    """
    def weight_fn(u, v, d):
        return min(
            alpha * edge.get("length", 1.0) + beta * edge.get("risk", 0.0)
            for edge in d.values()
        )
    return weight_fn


def edge_min(G, u, v, attr):
    return min(d.get(attr, 0) for d in G.get_edge_data(u, v).values())


def path_totals(G, path):
    total_length = sum(edge_min(G, path[i], path[i + 1], "length") for i in range(len(path) - 1))
    total_risk = sum(edge_min(G, path[i], path[i + 1], "risk") for i in range(len(path) - 1))
    return total_length, total_risk


def path_geometry(G, path):
    return [(float(G.nodes[n]["y"]), float(G.nodes[n]["x"])) for n in path]