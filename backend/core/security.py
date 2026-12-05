import ipaddress
import re
import socket
from typing import Optional
from urllib.parse import urlparse

from fastapi import Header
from pydantic import BaseModel

_CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")


class AuthenticatedUser(BaseModel):
    """Represents the active workspace user scoped by X-Client-Id (or local default)."""

    id: str = "local_workspace"
    email: str = ""
    display_name: str = "FraudShield User"
    access_token: str = ""


async def get_current_user(
    x_client_id: Optional[str] = Header(default=None, alias="X-Client-Id"),
) -> AuthenticatedUser:
    """Resolve workspace user without external login gate."""
    cid = (x_client_id or "").strip()
    if not _CLIENT_ID_RE.match(cid):
        cid = "local_workspace"
    return AuthenticatedUser(id=cid)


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
