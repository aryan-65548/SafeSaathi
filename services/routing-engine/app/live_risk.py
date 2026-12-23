"""Keeps the in-memory road graph in step with risk scores as they change."""
import asyncio
import json

import redis.asyncio as aioredis

UPDATES_CHANNEL = "heatmap_updates"  # changed cells, also forwarded to browsers
RELOAD_CHANNEL = "risk_reload"       # every score was rewritten


async def follow_risk_updates(risk_index, redis_url, load_lookup):
    """
    Pub/sub drops messages while we're disconnected, so every (re)subscribe
    also reloads all scores from the database.
    """
    while True:
        client = aioredis.from_url(redis_url, decode_responses=True)
        try:
            pubsub = client.pubsub()
            await pubsub.subscribe(UPDATES_CHANNEL, RELOAD_CHANNEL)
            async for message in pubsub.listen():
                if message["type"] == "message" and message["channel"] == UPDATES_CHANNEL:
                    for cell in json.loads(message["data"])["cells"]:
                        for bucket, score in cell["scores"].items():
                            risk_index.update(cell["h3_index"], bucket, score["risk_score"])
                elif message["channel"] == RELOAD_CHANNEL:
                    # Either a rescore, or the subscribe confirmation
                    risk_index.load(await asyncio.to_thread(load_lookup))
        except Exception as e:  # noqa: BLE001 - must keep following whatever fails
            print(f"Live risk updates interrupted, reconnecting: {e!r}")
            await asyncio.sleep(2)
        finally:
            await client.aclose()
