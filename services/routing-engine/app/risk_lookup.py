import h3
import numpy as np
from sqlalchemy import text

from app.time_buckets import TIME_BUCKETS

# Scores below this mean no recent incident within about 1.5 km (3 kernel bandwidths).
# The graph reaches far beyond the city, so thousands of cells are this low.
MIN_MEANINGFUL_SCORE = 0.01


def load_risk_lookup(engine):
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT h3_index, time_bucket, risk_score FROM risk_cells WHERE resolution = 8"
        )).fetchall()
    lookup = {}
    for row in rows:
        lookup.setdefault(row.h3_index, {})[row.time_bucket] = row.risk_score
    return lookup


class RiskIndex:
    """
    Normalized risk for every H3 cell the road graph touches.

    All edges in a cell share one `risk_by_bucket` dict, which is only ever
    mutated in place. Updating a cell therefore updates its edges in both the
    full graph and the simplified one built from it, without a rebuild.
    """

    def __init__(self, G):
        self._cells = {}
        self._caps = {b: 1.0 for b in TIME_BUCKETS}
        for u, v, data in G.edges(data=True):
            if "geometry" in data:
                midpoint = data["geometry"].interpolate(0.5, normalized=True)
                lat, lon = midpoint.y, midpoint.x
            else:
                lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
                lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
            cell = h3.latlng_to_cell(lat, lon, 8)
            data["risk_by_bucket"] = self._cells.setdefault(cell, {b: 0.0 for b in TIME_BUCKETS})

    def load(self, risk_lookup):
        # Normalize using a 95th-percentile cap rather than the raw max — a
        # single outlier cell (e.g. repeated test pokes at one coordinate)
        # would otherwise dominate the denominator and flatten every other
        # cell's relative risk toward zero. Anything above the cap clips to 1.0.
        # Near-zero cells are left out: counting them drags the cap so low
        # that a third of the city's roads end up at maximum risk.
        for b in TIME_BUCKETS:
            scores = [s[b] for s in risk_lookup.values() if s.get(b, 0.0) >= MIN_MEANINGFUL_SCORE]
            self._caps[b] = float(np.percentile(scores, 95)) if scores else 1.0

        for cell in self._cells:
            cell_scores = risk_lookup.get(cell, {})
            for b in TIME_BUCKETS:
                self.update(cell, b, cell_scores.get(b, 0.0))

        matched = sum(1 for cell in self._cells if cell in risk_lookup)
        print(f"Loaded risk: {matched}/{len(self._cells)} graph cells have a score")

    def update(self, cell, bucket, score):
        """Applies one raw score. The caps stay fixed until the next load()."""
        if cell in self._cells and bucket in self._caps:
            self._cells[cell][bucket] = min(score / self._caps[bucket], 1.0)
