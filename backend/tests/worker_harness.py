"""Run the real background worker (`app.worker`) in its own process against the fake GitHub.

Used by tests/test_job_recovery.py to kill a worker mid-job and start a new one. The
environment (DATABASE_URL, TOKEN_ENCRYPTION_KEY, …) is inherited from the test process, and the
fake repository is rebuilt deterministically, so both processes see the same commit and blobs.

    python -m tests.worker_harness <large_file_count> <stats_path>
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time

import httpx

from app.github import client as gh_client
from tests.fake_github import FakeGitHub


def large_repo(n: int) -> dict[str, str]:
    """n small, parseable Python modules that import each other (deterministic)."""
    files = {}
    for i in range(n):
        dep = f"from pkg.m{i - 1:05d} import f{i - 1:05d}\n\n\n" if i else ""
        files[f"pkg/m{i:05d}.py"] = f'{dep}def f{i:05d}(x):\n    """Module {i}."""\n    return x + {i}\n'
    return files


def build_fake(n: int, public: bool = True) -> FakeGitHub:
    fake = FakeGitHub()
    fake.public_repo = public
    fake.set_files(large_repo(n))
    return fake


def main() -> int:
    n, stats_path = int(sys.argv[1]), sys.argv[2]
    delay = float(os.environ.get("HARNESS_BLOB_DELAY", "0"))
    fake = build_fake(n)
    lock = threading.Lock()

    def handle(request: httpx.Request) -> httpx.Response:
        if delay and "/git/blobs/" in request.url.path:
            time.sleep(delay)
        response = fake.handle(request)
        if "/git/blobs/" in request.url.path:
            with lock, open(stats_path, "w", encoding="utf-8") as fh:  # survives a hard kill (rewritten per blob)
                json.dump({"pid": os.getpid(), "blobs": len(fake.requested_blobs)}, fh)
        return response

    gh_client.set_transport(httpx.MockTransport(handle))
    from app.worker import main as worker_main

    return worker_main(["--once", "--concurrency", "1"])


if __name__ == "__main__":
    sys.exit(main())
