from starlette.responses import JSONResponse

MAX_BODY_BYTES = 64 * 1024  # login and profile requests are tiny


class BodySizeLimitMiddleware:
    """
    Refuses oversized request bodies. The bytes are counted as they arrive, so
    leaving out the content-length header or lying in it doesn't get around it.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        messages, size, more = [], 0, True
        while more:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            more = message.get("more_body", False)
            if size > MAX_BODY_BYTES:
                await JSONResponse({"detail": "Request body too large"}, status_code=413)(scope, receive, send)
                return

        async def replay():
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)
