import os
import time

import httpx

from evalplatform.schemas import TargetResult

BASE_URL = os.environ.get("EVAL_TARGET_URL", "http://localhost:8001")
TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0)


def _ms(start):
    return round((time.perf_counter() - start) * 1000, 1)


def ask(question, client=None):
    """Call POST /ask once. Never raises: every failure comes back as ok=False."""
    own = client is None
    if own:
        client = httpx.Client(timeout=TIMEOUT)
    start = time.perf_counter()
    try:
        resp = client.post(BASE_URL + "/ask", json={"question": question})
    except httpx.HTTPError as exc:
        return TargetResult(
            ok=False,
            error=type(exc).__name__ + ": " + str(exc)[:200],
            client_latency_ms=_ms(start),
        )
    finally:
        if own:
            client.close()

    latency = _ms(start)
    if resp.status_code != 200:
        return TargetResult(
            ok=False,
            http_status=resp.status_code,
            error=resp.text[:300],
            client_latency_ms=latency,
        )
    try:
        data = resp.json()
        return TargetResult(
            ok=True,
            http_status=200,
            answer=data["answer"],
            refused=data.get("refused"),
            refusal_source=data.get("refusal_source"),
            citations=data.get("citations", []),
            citations_failed=data.get("citations_failed"),
            top_score=data.get("top_score"),
            server_latency_ms=data.get("latency_ms"),
            client_latency_ms=latency,
        )
    except (KeyError, TypeError, ValueError) as exc:
        return TargetResult(
            ok=False,
            http_status=200,
            error="bad response: " + type(exc).__name__ + ": " + str(exc)[:200],
            client_latency_ms=latency,
        )
