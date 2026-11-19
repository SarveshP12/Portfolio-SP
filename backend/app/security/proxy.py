"""Trust boundary between the Next.js proxy and this API.

When ``PROXY_SHARED_SECRET`` is set, the Next.js proxy (``src/app/api/backend/[...path]/route.ts``)
sends it in ``X-SOS-Proxy-Secret`` with every request, plus the visitor's address as seen by the
hosting platform in ``X-SOS-Client-IP``. The API then:

* refuses any request without the correct secret (only ``/health`` stays open for the platform's
  health checker), so the API's own public URL is no longer a second way in;
* takes the visitor's address only from ``X-SOS-Client-IP``, never from ``X-Forwarded-For``, which a
  direct caller controls.

Without the secret (local development, tests) behaviour is unchanged: the leftmost
``X-Forwarded-For`` entry is used, and the API is reachable directly.
"""

from __future__ import annotations

import hmac
import ipaddress

from starlette.requests import Request

from app.config import Settings

PROXY_SECRET_HEADER = "x-sos-proxy-secret"  # noqa: S105 - a header name, not a secret
CLIENT_IP_HEADER = "x-sos-client-ip"
OPEN_PATHS = frozenset({"/health"})


def proxy_verified(request: Request, settings: Settings) -> bool:
    expected = settings.proxy_shared_secret
    if not expected:
        return False
    supplied = request.headers.get(PROXY_SECRET_HEADER, "")
    return hmac.compare_digest(supplied.encode(), expected.encode())


def request_allowed(request: Request, settings: Settings) -> bool:
    """False only when a proxy secret is configured and this request does not carry it."""
    if not settings.proxy_shared_secret or request.url.path in OPEN_PATHS:
        return True
    return proxy_verified(request, settings)


def _valid_ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def client_address(request: Request, settings: Settings) -> str:
    """The visitor's address for per-client limits (best effort; never used for authorisation)."""
    if settings.proxy_shared_secret:
        if proxy_verified(request, settings):
            ip = _valid_ip(request.headers.get(CLIENT_IP_HEADER, ""))
            if ip:
                return ip
            return "proxy:unknown"
        # Not reachable through the middleware, but never trust caller-supplied headers here.
        return request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")
