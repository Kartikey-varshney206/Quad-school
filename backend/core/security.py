import hashlib
import ipaddress
import socket
import time
from typing import Dict, Tuple
from urllib.parse import urlparse

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from backend.core.config import settings

bearer_scheme = HTTPBearer(auto_error=False)

# Short-lived in-memory cache of verified Supabase tokens: sha256(token) -> (user, expires_at)
_TOKEN_CACHE: Dict[str, Tuple["AuthenticatedUser", float]] = {}
_CACHE_TTL_SECONDS = 60.0


class AuthenticatedUser(BaseModel):
    """Represents a verified Supabase-authenticated user."""

    id: str
    email: str = ""
    display_name: str = ""
    access_token: str


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Validate Supabase Bearer JWT using Supabase Auth /auth/v1/user (works with URL + anon key)."""
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase authentication is not configured on the backend.",
        )

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer authentication token.",
        )

    token = credentials.credentials.strip()
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = time.monotonic()

    cached = _TOKEN_CACHE.get(token_hash)
    if cached and cached[1] > now:
        return cached[0]

    auth_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/user"
    headers = {
        "apikey": settings.supabase_anon_key,
        "Authorization": f"Bearer {token}",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(auth_url, headers=headers)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to reach Supabase authentication service: {exc}",
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    data = resp.json()
    user_id = data.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token did not resolve to a valid user.",
        )

    metadata = data.get("user_metadata") or {}
    user = AuthenticatedUser(
        id=str(user_id),
        email=data.get("email") or "",
        display_name=metadata.get("display_name") or metadata.get("full_name") or "",
        access_token=token,
    )
    _TOKEN_CACHE[token_hash] = (user, now + _CACHE_TTL_SECONDS)
    return user


def validate_public_http_url(raw_url: str) -> str:
    """Validate URL scheme and reject private, loopback, link-local, or reserved IPs (SSRF guard)."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are permitted.")
    if not parsed.hostname:
        raise ValueError("URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or hostname.endswith(".local"):
        raise ValueError("Local or internal hostnames are blocked for security.")

    try:
        infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{hostname}': {exc}") from exc

    for info in infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise ValueError(f"Target IP {ip_str} is not a public routable address.")

    return raw_url.strip()
