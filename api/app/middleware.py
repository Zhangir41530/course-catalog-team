"""Pure ASGI middleware: counts SQL queries per request (X-SQL-Queries)."""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.db import QueryCounter, query_counter


class SqlQueryCounterMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        counter = QueryCounter()
        token = query_counter.set(counter)

        async def send_with_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-sql-queries", str(counter.count).encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            query_counter.reset(token)
