from dataclasses import dataclass, field
from typing import List
from urllib.parse import urljoin

import httpx

from backend.core.security import validate_public_http_url

MAX_REDIRECTS = 5
MAX_HTML_BYTES = 512 * 1024


@dataclass
class SafeFetchResult:
    final_url: str
    status_code: int
    redirect_chain: List[str] = field(default_factory=list)
    html_snippet: str = ""
    content_type: str = ""


async def ssrf_safe_fetch(url: str) -> SafeFetchResult:
    """Fetch an HTTP/HTTPS page safely by validating public IPs on the initial URL and every redirect hop."""
    current_url = validate_public_http_url(url)
    chain: List[str] = [current_url]

    async with httpx.AsyncClient(
        timeout=10.0,
        follow_redirects=False,
        headers={"User-Agent": "FraudShieldAI-SafeInspector/0.1"},
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            resp = await client.get(current_url)
            if resp.status_code in {301, 302, 303, 307, 308} and resp.headers.get("location"):
                next_url = urljoin(current_url, resp.headers["location"])
                current_url = validate_public_http_url(next_url)
                chain.append(current_url)
                continue

            ctype = resp.headers.get("content-type", "")
            raw_text = resp.text[:MAX_HTML_BYTES] if "html" in ctype.lower() or "text" in ctype.lower() else ""
            return SafeFetchResult(
                final_url=current_url,
                status_code=resp.status_code,
                redirect_chain=chain,
                html_snippet=raw_text,
                content_type=ctype,
            )

    raise ValueError("Exceeded maximum safe redirect hops (5).")
