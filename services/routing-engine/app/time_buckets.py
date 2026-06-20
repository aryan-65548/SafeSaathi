from datetime import datetime, timedelta

IST_OFFSET = timedelta(hours=5, minutes=30)
TIME_BUCKETS = ["day", "evening", "night"]
CROSS_BUCKET_WEIGHT = 0.4  # how much an incident in one bucket informs risk in the others


def get_bucket_for_hour(hour: int) -> str:
    if 6 <= hour < 18:
        return "day"
    elif 18 <= hour < 22:
        return "evening"
    return "night"


def get_bucket(dt_utc: datetime) -> str:
    ist = dt_utc + IST_OFFSET
    return get_bucket_for_hour(ist.hour)


def current_bucket() -> str:
    return get_bucket(datetime.utcnow())
