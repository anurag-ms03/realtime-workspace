# backend/app/middleware/rate_limit.py
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.rate_limit import check_rate_limit
from app.core.security import decode_token

# Stricter limits on unauthenticated auth endpoints — these are the brute-force
# surface (credential stuffing on login, enumeration on password reset).
AUTH_PATHS = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/password-reset",
    "/api/v1/auth/password-reset/confirm",
)
AUTH_LIMIT = 10
AUTH_WINDOW = 60  # 10 requests/minute per IP

# General limit for authenticated traffic. Benchmark showed ~15 req/s per user
# under normal load, so 300/min (~5 req/s sustained) is generous for real usage
# while still capping a runaway client.
DEFAULT_LIMIT = 300
DEFAULT_WINDOW = 60

# Paths that should never be rate limited.
EXEMPT_PATHS = ("/api/docs", "/openapi.json", "/health", "/ws")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if path.startswith(EXEMPT_PATHS):
            return await call_next(request)

        if path in AUTH_PATHS:
            # Unauthenticated surface: limit per IP.
            identifier = f"ip:{_client_ip(request)}:{path}"
            limit, window = AUTH_LIMIT, AUTH_WINDOW
        else:
            # Authenticated surface: prefer per-user, fall back to per-IP when
            # there's no usable token (middleware runs before dependencies, so
            # we decode here rather than relying on get_current_user).
            identifier = None
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                payload = decode_token(auth_header[7:])
                if payload and payload.get("sub"):
                    identifier = f"user:{payload['sub']}"
            if identifier is None:
                identifier = f"ip:{_client_ip(request)}"
            limit, window = DEFAULT_LIMIT, DEFAULT_WINDOW

        allowed, remaining = check_rate_limit(identifier, limit, window)

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={
                    "Retry-After": str(window),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response