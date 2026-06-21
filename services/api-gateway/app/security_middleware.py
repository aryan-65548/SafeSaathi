import re
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

SUSPICIOUS_PATTERNS = [
    re.compile(r"(\bunion\b.*\bselect\b)", re.IGNORECASE),
    re.compile(r"(--|;--|;\s*drop\s)", re.IGNORECASE),
    re.compile(r"<\s*script", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"\bor\b\s+['\"]?1['\"]?\s*=\s*['\"]?1", re.IGNORECASE),
]

MAX_BODY_BYTES = 1_000_000  # auth payloads are tiny; this is generous headroom


class BasicSecurityMiddleware(BaseHTTPMiddleware):
    """
    Defense-in-depth at the gateway edge: rejects oversized bodies and
    obviously malicious-looking payloads (classic SQLi/XSS patterns)
    before they reach any business logic. This does NOT replace
    parameterized queries (already used everywhere via SQLAlchemy) — it's
    a belt-and-suspenders layer, not a substitute for query safety, and
    not a claim to be a full production WAF.
    """
    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "Request body too large"}, status_code=413)

        if request.method in ("POST", "PUT", "PATCH"):
            body = await request.body()
            text = body.decode("utf-8", errors="ignore")
            for pattern in SUSPICIOUS_PATTERNS:
                if pattern.search(text):
                    return JSONResponse({"detail": "Request rejected by security filter"}, status_code=400)

            async def receive():
                return {"type": "http.request", "body": body}
            request._receive = receive

        return await call_next(request)
