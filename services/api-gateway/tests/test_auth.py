import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import redis
from jose import jwt
from sqlalchemy import text


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


def forgot(api, outbox, email):
    response = api("POST", "/forgot-password", email=email)
    return response, outbox[-1][1] if outbox else None


# Accounts and login

def test_email_case_is_ignored(api, email):
    assert api("POST", "/signup", email=email.upper(), password="password123").status_code == 400
    assert api.login(email.upper()).status_code == 200


def test_older_accounts_that_differ_only_by_case_both_work(api, email, database):
    older = email.split("@")[0].upper() + "X@example.com"
    with database.begin() as conn:
        for address in (older, older.lower()):
            conn.execute(text(
                "INSERT INTO users (email, hashed_password) SELECT :new, hashed_password FROM users WHERE email = :old"
            ), {"new": address, "old": email})
    for address in (older, older.lower()):
        token = api.login(address).json()["access_token"]
        assert api("GET", "/me", token).json()["email"] == address


def test_lockout_ends_cleanly(api, email, database):
    for _ in range(5):
        assert api.login(email, "wrong-password").status_code == 401
    assert api.login(email).status_code == 403

    with database.begin() as conn:
        conn.execute(text("UPDATE users SET locked_until = '2000-01-01' WHERE email = :e"), {"e": email})
    assert api.login(email, "wrong-password").status_code == 401  # one typo doesn't lock it again
    assert api.login(email).status_code == 200


def test_profile_is_private_and_not_in_the_token(api, email):
    token = api.login(email).json()["access_token"]
    updated = api("PUT", "/profile", token, name="Asha", angel_name="Mum", angel_phone="9876543210")
    token = updated.json()["access_token"]

    assert api("GET", "/me").status_code == 401
    assert api("GET", "/me", token).json()["angel_phone"] == "9876543210"
    assert not {"angel_name", "angel_phone"} & set(jwt.get_unverified_claims(token))


def test_guardian_can_be_saved_before_a_name(api, email):
    token = api.login(email).json()["access_token"]
    assert api("PUT", "/profile", token, angel_name="Mum", angel_phone="123").status_code == 200
    assert api("PUT", "/profile", token, name="  ").status_code == 400
    assert api("GET", "/me", token).json()["angel_name"] == "Mum"


# Refresh tokens

def test_two_tabs_refreshing_together_both_stay_logged_in(api, email):
    first = api.login(email).json()["refresh_token"]
    tab_a, tab_b = api.refresh(first), api.refresh(first)
    assert (tab_a.status_code, tab_b.status_code) == (200, 200)
    for tab in (tab_a, tab_b):
        assert api.refresh(tab.json()["refresh_token"]).status_code == 200


def test_reusing_an_old_refresh_token_logs_out_every_session(api, email, database):
    stolen = api.login(email).json()["refresh_token"]
    current = api.refresh(stolen).json()["refresh_token"]
    with database.begin() as conn:
        conn.execute(text("UPDATE refresh_tokens SET rotated_at = rotated_at - interval '1 minute'"))

    assert api.refresh(stolen).status_code == 401
    assert api.refresh(current).status_code == 401


# Password reset

def test_reset_changes_the_password_and_logs_out_every_session(api, email, outbox):
    rotated = api.login(email).json()["refresh_token"]
    active = api.refresh(rotated).json()["refresh_token"]
    _, code = forgot(api, outbox, email)

    assert api.reset(email, code).status_code == 200
    assert api.reset(email, code).status_code == 400  # only works once
    assert api.login(email).status_code == 401
    assert api.login(email, "newpassword1").status_code == 200
    assert api.refresh(active).status_code == 401
    assert api.refresh(rotated).status_code == 401  # even within the two-tab grace period


def test_code_stops_working_after_five_wrong_tries(api, email, outbox):
    _, code = forgot(api, outbox, email)
    for _ in range(5):
        assert api.reset(email, wrong(code)).status_code == 400
    assert api.reset(email, code).status_code == 400

    _, code = forgot(api, outbox, email)
    for _ in range(4):
        api.reset(email, wrong(code))
    assert api.reset(email, code).status_code == 200


def test_parallel_guesses_cannot_pass_the_limit(api, email, outbox, monkeypatch):
    from app import auth_routes

    forgot(api, outbox, email)
    compared = []
    real = auth_routes.hmac.compare_digest
    monkeypatch.setattr(auth_routes.hmac, "compare_digest", lambda a, b: compared.append(1) or real(a, b))
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda _: auth_routes.use_otp(email, "not-it"), range(30)))
    assert len(compared) == 5


def test_codes_per_hour_are_limited_without_saying_so(api, email, outbox):
    responses = [forgot(api, outbox, email)[0] for _ in range(6)]
    assert len(outbox) == 5
    assert len({(r.status_code, r.text) for r in responses}) == 1


def test_forgot_password_does_not_reveal_who_has_an_account(api, email, outbox):
    known, _ = forgot(api, outbox, email)
    unknown, _ = forgot(api, outbox, "nobody@example.com")
    assert (known.status_code, known.text) == (unknown.status_code, unknown.text)
    assert [address for address, _ in outbox] == [email]


def test_code_is_not_stored_or_logged_in_plain_text(api, email, capsys):
    from app import auth_routes

    code = auth_routes.create_otp(email)
    assert auth_routes._redis_client.get(f"password-reset:{email}") != code
    auth_routes.send_otp_email(email, code)
    assert code not in capsys.readouterr().out


# Protection for every endpoint

def test_rate_limit(api):
    from tests.conftest import clear_rate_limits

    clear_rate_limits()
    body = {"email": "nobody@example.com"}
    codes = [api.client.post("/auth/forgot-password", json=body).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3
    assert 429 in codes


def test_login_still_works_when_redis_is_down(api, email, monkeypatch):
    from app import rate_limit

    down = redis.from_url("redis://localhost:1")
    monkeypatch.setattr(rate_limit, "_redis_client", down)
    response = api.client.post("/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200


@pytest.mark.parametrize("password", ["blue--horse-42", "<script>1 or 1=1", "union select"])
def test_unusual_passwords_are_allowed(api, email, outbox, password):
    _, code = forgot(api, outbox, email)
    assert api.reset(email, code, password).status_code == 200
    assert api.login(email, password).status_code == 200


def test_oversized_bodies_are_refused(api):
    big = b"x" * 100_000
    assert api.client.post("/auth/login", content=big).status_code == 413
    # Sent in chunks there is no content-length header to check
    assert api.client.post("/auth/login", content=iter([big[:50_000], big[50_000:]])).status_code == 413


@pytest.mark.parametrize(("origin", "allowed"), [
    ("http://localhost:3000", True), ("https://app.example.com", True), ("https://evil.example", False),
])
def test_only_configured_websites_may_call_the_api(api, origin, allowed):
    # A refused request must carry the header too, or the browser hides the real error
    for content in (b"{}", b"x" * 100_000):
        response = api.client.post("/auth/login", content=content, headers={"Origin": origin})
        assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)


def test_health(api):
    assert api.client.get("/healthz").status_code == 200
    assert api.client.get("/healthz/db").status_code == 200


def test_token_says_when_the_account_was_created(api, email):
    created = jwt.get_unverified_claims(api.login(email).json()["access_token"])["created"]
    assert abs(time.time() - created) < 60
