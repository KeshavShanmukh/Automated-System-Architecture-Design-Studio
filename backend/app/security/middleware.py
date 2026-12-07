"""Security middleware: sliding-window rate limiter, CSRF guard, and security headers."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.security.crypto import constant_time_equals, hash_token

SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
CSRF_EXEMPT_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/password/reset-request",
    "/api/v1/auth/password/reset-confirm",
    "/api/v1/auth/passkeys/login/options",
    "/api/v1/auth/passkeys/login/verify",
    "/api/v1/health",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests_per_minute: int = 240):
        super().__init__(app)
        self.max_requests = max_requests_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "RATE_LIMITED", "message": "Rate limit exceeded. Try again shortly."}},
            )
        bucket.append(now)
        return await call_next(request)


class CSRFMiddleware(BaseHTTPMiddleware):
    """Enforces X-CSRF-Token header matching for cookie-authenticated state-changing requests."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.method in SAFE_HTTP_METHODS or request.url.path in CSRF_EXEMPT_PATHS:
            return await call_next(request)

        settings = get_settings()
        session_cookie = request.cookies.get(settings.session_cookie_name)
        if not session_cookie:
            # Unauthenticated calls fail downstream auth dependency; skip CSRF block here
            return await call_next(request)

        csrf_cookie = request.cookies.get("asads_csrf")
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_cookie or not csrf_header or not constant_time_equals(csrf_cookie, csrf_header):
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "CSRF_VALIDATION_FAILED",
                        "message": "Missing or invalid CSRF protection token.",
                    }
                },
            )
        # Also bind CSRF cookie signature check via state if needed
        _ = hash_token(csrf_cookie)
        return await call_next(request)
