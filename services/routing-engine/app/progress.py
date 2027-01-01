"""
Follows someone along a route they were given.

Keeps nothing: the browser sends the route, its last few GPS fixes and the
progress confirmed so far with every request. A single fix can be wrong by a
street or more, so passing a turn, leaving the route and arriving all need two
fixes that agree.
"""
from typing import NamedTuple, Optional

import numpy as np

from app.routing import HEADING_M, metres_from

MAX_AGE_S = 30
MAX_ACCURACY_M = 60  # worse than this could be the next street
ROAD_WIDTH_M = 25  # the path is a road's centre line
BACKTRACK_M = 30  # going back less than this past a turn is GPS drift
ARRIVE_M = 25

# Where a route crosses or repeats itself, several places fit a fix. Each metre
# between a place and the last known one counts as this much extra error, so
# the nearest wins, and going on beats going back.
FORWARD_COST, BACKWARD_COST = 0.02, 0.1


class Match(NamedTuple):
    along_m: Optional[float]  # None if the fix is off the route
    offset_m: float


class Track:
    """A path measured in metres."""

    def __init__(self, path):
        lat, lon = np.array(path, dtype=float).T
        self._origin = lat[0], lon[0]
        self._points = np.column_stack(metres_from(*self._origin, lat, lon))
        self._vectors = np.diff(self._points, axis=0)
        self._lengths = np.hypot(*self._vectors.T)
        self.starts = np.concatenate([[0.0], np.cumsum(self._lengths)])  # distance along to each point
        self.total = float(self.starts[-1])

    def match(self, fix, along_m):
        """The best place for a fix, given the last known progress (None if there is none)."""
        position = np.array(metres_from(*self._origin, fix.lat, fix.lon))
        before = self._points[:-1]
        squared = np.maximum(self._lengths ** 2, 1e-9)  # repeated points have no length
        share = np.clip(((position - before) * self._vectors).sum(axis=1) / squared, 0, 1)
        offset = np.hypot(*(before + share[:, None] * self._vectors - position).T)

        on_route = offset <= ROAD_WIDTH_M + fix.accuracy_m
        if not on_route.any():
            return Match(None, float(offset.min()))
        along = self.starts[:-1] + share * self._lengths
        cost = offset
        if along_m is not None:
            jump = along - along_m
            cost = offset + np.where(jump > 0, FORWARD_COST, -BACKWARD_COST) * jump
        best = int(np.argmin(np.where(on_route, cost, np.inf)))
        return Match(float(along[best]), float(offset[best]))

    def bearing(self, along_m):
        ahead = min(along_m + HEADING_M, self.total)
        behind = max(ahead - HEADING_M, 0.0)
        north, east = (
            np.interp(ahead, self.starts, axis) - np.interp(behind, self.starts, axis) for axis in self._points.T
        )
        return round(float(np.degrees(np.arctan2(east, north)))) % 360


def last_passed(turns, along_m):
    """The last step passed. Never the final one, so there is always a next step."""
    return min(int(np.searchsorted(turns, along_m, side="right")) - 1, len(turns) - 2)


def confirmed(turns, along_m, latest, previous):
    """
    The new progress. `latest` can move freely between two turns, but only goes
    past one if `previous` (None if there was no such fix) agrees.
    """
    leg = last_passed(turns, along_m)
    passed, ahead = float(turns[leg]), float(turns[leg + 1])
    if latest >= ahead and leg < len(turns) - 2:
        if previous is None or previous < ahead:
            return max(passed, ahead - 1)  # just before the turn
        return min(latest, previous)
    if latest < passed and (previous is None or max(latest, previous) > passed - BACKTRACK_M):
        return passed
    return latest


def route_progress(path, steps, fixes, along_m=None):
    """See ProgressRequest and ProgressResponse."""
    track = Track(path)
    turns = track.starts[[step.path_index for step in steps]]
    usable = [fix for fix in fixes if fix.age_s <= MAX_AGE_S and fix.accuracy_m <= MAX_ACCURACY_M]
    matches = [track.match(fix, along_m) for fix in usable[-2:]]

    along = min(along_m or 0.0, track.total)
    off_route_m = None
    if not matches:
        status = "weak_gps"
    else:
        latest = matches[-1]
        previous = matches[0].along_m if len(matches) == 2 else None
        if latest.along_m is None:
            status = "checking"
            if len(matches) == 2 and previous is None:
                status, off_route_m = "off_route", round(latest.offset_m)
        elif previous is not None and track.total - min(latest.along_m, previous) <= ARRIVE_M:
            status, along = "arrived", track.total
        else:
            status, along = "on_route", confirmed(turns, along, latest.along_m, previous)

    following = last_passed(turns, along) + 1
    to_step = float(turns[following]) - along
    leg_length = float(turns[following] - turns[following - 1])
    leg_left = to_step / leg_length if leg_length > 0 else 0.0
    remaining_s = leg_left * steps[following - 1].duration_s + sum(step.duration_s for step in steps[following:])
    started = along_m is not None or status in ("on_route", "arrived")
    return {
        "status": status,
        "step_index": following,
        "distance_to_step_m": round(to_step),
        "remaining_m": round(track.total - along),
        "remaining_s": round(remaining_s),
        "bearing": track.bearing(along),
        "off_route_m": off_route_m,
        "along_m": along if started else None,  # not rounded, or a passed turn could come back
    }
