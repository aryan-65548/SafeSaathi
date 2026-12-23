import http.server
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
import redis
from sqlalchemy import text

from app import pdf

PHONE_STORY = "A man near the station said call me on 98765 43210 at night"


# Privacy

def test_phone_number_is_never_shown(api, database, monkeypatch):
    created = api.report(PHONE_STORY)
    assert created.status_code == 201
    # Older rows have a timeline built from the unredacted text
    with database.begin() as conn:
        conn.execute(text("UPDATE incident_reports_service SET timeline = CAST(:t AS json)"),
                     {"t": '{"who": "%s", "where": "%s"}' % (PHONE_STORY, PHONE_STORY)})

    shown = []
    paragraph = pdf.Paragraph
    monkeypatch.setattr(pdf, "Paragraph", lambda t, style: (shown.append(t), paragraph(t, style))[1])
    assert api.pdf(created.json()["id"]).content.startswith(b"%PDF")
    assert "[REDACTED_PHONE]" in " ".join(shown)
    for output in (created.text, api.client.get("/incidents").text, " ".join(shown)):
        assert "43210" not in output


def test_exact_location_and_reporter_are_never_shown(api, database, monkeypatch):
    shown = []
    paragraph = pdf.Paragraph
    monkeypatch.setattr(pdf, "Paragraph", lambda t, style: (shown.append(t), paragraph(t, style))[1])
    api.user = {"user_id": 7654321, "role": "user"}
    report_id = api.report(lat=21.170325, lon=72.831059, anonymous=False).json()["id"]
    api.pdf(report_id)
    for output in (api.client.get("/incidents").text, " ".join(shown)):
        assert "21.17" in output
        assert "21.1703" not in output
        assert "7654321" not in output
    with database.connect() as conn:  # the risk map still gets the exact place
        assert conn.execute(text("SELECT lat FROM incident_reports_service")).scalar() == 21.170325


# PDF export

def test_pdf_never_fetches_addresses_from_a_report(api):
    fetched = []

    class Target(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            fetched.append(self.path)
            self.send_error(404)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Target)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        address = f"http://127.0.0.1:{server.server_port}/internal"
        report = api.report(f'He was near <img src="{address}" width="9" height="9"/> the station').json()
        assert api.pdf(report["id"]).status_code == 200
    finally:
        server.shutdown()
    assert fetched == []


@pytest.mark.parametrize("story", ["He stood < 5 metres away <b and shouted", "R&D office &amp; <para>", "one\ntwo", "x" * 5000], ids=["tag", "ampersand", "newline", "long"])
def test_pdf_accepts_any_text(api, story):
    assert api.pdf(api.report(story).json()["id"]).content.startswith(b"%PDF")


# Category

def test_the_reporters_category_wins(api):
    story = "Someone in a white car asked for directions"
    detected = api.report(story).json()
    assert (detected["category"], detected["category_confident"]) == ("harassment", False)
    chosen = api.report(story, category="stalking").json()
    assert (chosen["category"], chosen["category_confident"]) == ("stalking", True)
    # Details in the text still count
    assert api.report("He had a knife", category="theft").json()["severity"] == 5
    assert api.report(story, category="nonsense").status_code == 422


# Validation

@pytest.mark.parametrize("bad", [
    {"raw_text": "   "}, {"raw_text": "x" * 5001}, {"lat": 999}, {"lon": -181}, {"lat": "NaN"}, {"lat": "Infinity"},
])
def test_invalid_reports_are_refused(api, bad):
    assert api.report(**bad).status_code == 422
    assert api.client.get("/incidents").json() == []


def test_control_characters_are_removed(api):
    report = api.report("He \x00shouted\x07\nat me").json()
    assert report["redacted_text"] == "He  shouted \nat me"
    assert api.pdf(report["id"]).status_code == 200


# Votes

def vote(api, report_id, kind, user_id):
    api.user = {"user_id": user_id, "role": "user"}
    return api.client.post(f"/incidents/{report_id}/{kind}")


def test_one_vote_per_person(api):
    report_id = api.report().json()["id"]
    for _ in range(20):
        last = vote(api, report_id, "upvote", user_id=2).json()
    assert (last["upvotes"], last["downvotes"]) == (1, 0)

    changed = vote(api, report_id, "downvote", user_id=2).json()
    assert (changed["upvotes"], changed["downvotes"]) == (0, 1)
    assert vote(api, report_id, "upvote", user_id=3).json()["upvotes"] == 1

    [listed] = api.client.get("/incidents").json()
    assert (listed["upvotes"], listed["downvotes"], listed["my_vote"]) == (1, 1, 1)
    assert vote(api, 999999, "upvote", user_id=2).status_code == 404


def test_simultaneous_votes_are_counted_once(api):
    report_id = api.report().json()["id"]
    api.user = {"user_id": 2, "role": "user"}
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: api.client.post(f"/incidents/{report_id}/upvote").status_code, range(16)))
    assert set(codes) == {200}
    assert api.client.get("/incidents").json()[0]["upvotes"] == 1


def test_no_voting_on_your_own_report(api):
    report_id = api.report(anonymous=False).json()["id"]
    assert vote(api, report_id, "upvote", user_id=1).status_code == 400


# Feed

def test_paging_neither_skips_nor_repeats(api):
    ids = [api.report().json()["id"] for _ in range(5)]
    first = api.client.get("/incidents", params={"limit": 2}).json()
    newest = api.report().json()["id"]  # arrives while someone is scrolling
    second = api.client.get("/incidents", params={"limit": 2, "before": first[-1]["id"]}).json()
    last = api.client.get("/incidents", params={"limit": 2, "before": second[-1]["id"]}).json()
    assert [r["id"] for r in first + second + last] == ids[::-1]
    assert newest not in ids
    assert api.client.get("/incidents", params={"limit": 1000}).status_code == 422


def test_filter_by_category(api):
    api.report(category="theft")
    api.report(category="stalking")
    assert [r["category"] for r in api.client.get("/incidents", params={"category": "theft"}).json()] == ["theft"]


# Time of the incident

def test_incident_time_reaches_the_risk_map(api):
    night = (datetime.now(timezone.utc) - timedelta(days=3)).replace(hour=18, minute=30, second=0, microsecond=0)
    in_india = night.astimezone(timezone(timedelta(hours=5, minutes=30)))
    assert api.report(occurred_at=in_india.isoformat()).status_code == 201

    [message] = api.stream()
    assert datetime.fromisoformat(message["occurred_at"]) == night.replace(tzinfo=None)
    [listed] = api.client.get("/incidents").json()
    assert datetime.fromisoformat(listed["occurred_at"].replace("Z", "+00:00")) == night.replace(minute=0)


@pytest.mark.parametrize("offset", [timedelta(hours=1), timedelta(days=-400)])
def test_impossible_incident_times_are_refused(api, offset):
    assert api.report(occurred_at=(datetime.now(timezone.utc) + offset).isoformat()).status_code == 422


def test_incident_time_needs_a_timezone(api):
    assert api.report(occurred_at="2026-12-20T22:00:00").status_code == 422


# Delivery to the risk map

def test_reports_sent_while_redis_is_down_arrive_later_in_order(api, monkeypatch):
    from app import outbox

    with monkeypatch.context() as down:
        down.setattr(outbox, "r_client", redis.from_url("redis://localhost:1"))
        ids = [api.report().json()["id"] for _ in range(3)]
    assert api.stream() == []

    assert outbox.publish_pending() == 3
    assert [m["source_id"] for m in api.stream()] == [f"report-{i}" for i in ids]
    assert outbox.publish_pending() == 0  # nothing is sent twice


def test_simultaneous_senders_do_not_repeat_messages(api, monkeypatch):
    from app import outbox

    with monkeypatch.context() as down:
        down.setattr(outbox, "r_client", redis.from_url("redis://localhost:1"))
        for _ in range(10):
            api.report()
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda _: outbox.publish_pending(), range(6)))
    outbox.publish_pending()
    assert len(api.stream()) == 10


# Trust signals for the risk map

def test_worker_can_spot_repeat_reporters_without_their_id(api):
    api.user = {"user_id": 7654321, "role": "user"}
    api.report()
    api.report()
    api.user = {"user_id": 2, "role": "user", "account_created": time.time() - 3600}
    api.report()
    first, second, other = api.stream()
    assert first["reporter"] == second["reporter"] != other["reporter"]
    assert "7654321" not in str(first)
    assert (first["established"], other["established"]) == ("1", "0")


def test_votes_reach_the_worker_but_not_from_new_accounts(api):
    report_id = api.report().json()["id"]
    vote(api, report_id, "upvote", user_id=2)
    vote(api, report_id, "upvote", user_id=2)  # no change, so no message
    api.user = {"user_id": 3, "role": "user", "account_created": time.time()}
    shown = api.client.post(f"/incidents/{report_id}/downvote").json()
    assert (shown["upvotes"], shown["downvotes"]) == (1, 1)

    votes = [m for m in api.stream() if m.get("type") == "votes"]
    assert [(m["upvotes"], m["downvotes"]) for m in votes] == [("1", "0"), ("1", "0")]
    assert votes[0]["source_id"] == f"report-{report_id}"


def test_report_limit_is_per_person(api):
    api.unlimited = False
    codes = [api.report().status_code for _ in range(12)]
    assert codes == [201] * 10 + [429] * 2
    api.user = {"user_id": 2, "role": "user"}
    assert api.report().status_code == 201


def test_reports_are_accepted_while_redis_is_down(api, monkeypatch):
    from app import main, outbox

    down = redis.from_url("redis://localhost:1")
    with monkeypatch.context() as patch:
        patch.setattr(main, "r_client", down)
        patch.setattr(outbox, "r_client", down)
        api.unlimited = False
        assert api.report().status_code == 201
