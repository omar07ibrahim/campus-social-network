"""Rough latency check of the feed (NFR-1) against a running backend.

Run from backend/ while the server is up:  python -m scripts.perf_check
Measures 200 GET /posts requests with 1 and with 20 concurrent clients. This is a local
sanity check, not the 200-user load test described in Assignment 1.
"""

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

BASE = "http://localhost:8000"


def main() -> None:
    """Sign in as a demo user and print median and p95 latency."""
    token = httpx.post(
        f"{BASE}/auth/login", json={"email": "omar@mbzuai.ac.ae", "password": "campus123"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    with httpx.Client(headers=headers) as client:

        def one(_: int) -> float:
            start = time.perf_counter()
            client.get(f"{BASE}/posts").raise_for_status()
            return (time.perf_counter() - start) * 1000

        one(0)  # warm-up
        for workers in (1, 20):
            with ThreadPoolExecutor(workers) as pool:
                latencies = sorted(pool.map(one, range(200)))
            p95 = latencies[int(0.95 * len(latencies)) - 1]
            print(
                f"{workers:>2} concurrent: median {statistics.median(latencies):.0f} ms, "
                f"p95 {p95:.0f} ms"
            )


if __name__ == "__main__":
    main()
