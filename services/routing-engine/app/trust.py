"""
How much one live report may move the risk map. Without this, a single person
could mark any street as dangerous, or safe streets around it as detours.
"""

NEARBY_M = 500.0  # reports this close describe the same place
SAME_PERIOD_DAYS = 14  # and this close in time can support each other
MEMORY_DAYS = 30  # how long a reporter's repeats are noticed, then their hash is erased


def trust_score(established=True, prior_reports=0, corroborations=0, upvotes=0, downvotes=0) -> float:
    """
    From 0 to 1, multiplied by severity.

    One unconfirmed report counts half, or a quarter from a new account. Each
    other established person reporting nearby halves the remaining doubt, and a
    net upvote does a quarter of that. Each repeat by the same person counts a
    quarter of the one before. Net downvotes reduce it, but never by more than
    three quarters: a group must not be able to silence a real report.
    """
    doubt = 0.5 if established else 0.75
    net_votes = upvotes - downvotes
    doubt *= 0.5 ** (corroborations + 0.25 * max(net_votes, 0))
    disputed = max(0.8 ** max(-net_votes, 0), 0.25)
    return (1 - doubt) * 0.25 ** prior_reports * disputed
