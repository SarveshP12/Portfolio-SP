"""Thin, read-only GitHub REST client.

Every method is a GET against api.github.com (or a configured GHES URL).
Tokens live only inside this object and are never logged or echoed in errors.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import httpx

API_VERSION = "2022-11-28"
USER_AGENT = "sarvesh-os-repository-sync"
_LINK_NEXT = re.compile(r'<([^>]+)>;\s*rel="next"')
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_SHA_RE = re.compile(r"^[0-9a-f]{40,64}$")


def _repo(full_name: str) -> str:
    if not _REPO_RE.match(full_name) or ".." in full_name:
        raise GitHubError(0, "invalid repository name")
    return full_name


def _sha(sha: str) -> str:
    if not _SHA_RE.match(sha):
        raise GitHubError(0, "invalid object id")
    return sha


# Tests inject an httpx.MockTransport here.
_transport: httpx.BaseTransport | None = None


def set_transport(transport: httpx.BaseTransport | None) -> None:
    global _transport
    _transport = transport


def build_http_client(timeout: float = 20.0) -> httpx.Client:
    return httpx.Client(timeout=timeout, transport=_transport, follow_redirects=False)


class GitHubError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"GitHub API {status}: {message}")
        self.status = status
        self.message = message

    @property
    def is_auth_error(self) -> bool:
        return self.status == 401

    @property
    def is_not_found(self) -> bool:
        return self.status == 404


def _error_from(resp: httpx.Response) -> GitHubError:
    message = resp.reason_phrase or "error"
    try:
        body = resp.json()
        if isinstance(body, dict) and isinstance(body.get("message"), str):
            message = body["message"][:300]
    except ValueError:
        pass
    if resp.status_code == 403 and resp.headers.get("x-ratelimit-remaining") == "0":
        message = f"rate limit exhausted (resets at epoch {resp.headers.get('x-ratelimit-reset', '?')})"
    return GitHubError(resp.status_code, message)


class GitHubClient:
    def __init__(self, token: str, api_url: str = "https://api.github.com", http: httpx.Client | None = None) -> None:
        self._api = api_url.rstrip("/")
        self._http = http or build_http_client()
        self._owns_http = http is None
        self._headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": USER_AGENT,
        }

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> GitHubClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- transport -------------------------------------------------------
    def _url(self, path: str) -> str:
        return path if path.startswith("http") else f"{self._api}{path}"

    def _get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        url = self._url(path)
        if not url.startswith(self._api + "/"):
            raise GitHubError(0, "refusing to follow a link outside the GitHub API")
        resp = self._http.get(url, params=params, headers=self._headers)
        if resp.status_code >= 400:
            raise _error_from(resp)
        return resp

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._get(path, params)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    def paginate(self, path: str, params: dict[str, Any] | None = None, max_items: int = 1000) -> Iterator[Any]:
        params = {"per_page": 100, **(params or {})}
        url: str | None = path
        yielded = 0
        first = True
        while url and yielded < max_items:
            resp = self._get(url, params if first else None)
            first = False
            if resp.status_code == 204 or not resp.content:
                return
            data = resp.json()
            items = data.get("repositories", []) if isinstance(data, dict) else data
            for item in items:
                yield item
                yielded += 1
                if yielded >= max_items:
                    return
            match = _LINK_NEXT.search(resp.headers.get("link", ""))
            url = match.group(1) if match else None

    def graphql(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        """POST a GraphQL query; returns `data`. GraphQL errors (HTTP 200 with `errors`) raise GitHubError."""
        resp = self._http.post(
            f"{self._api}/graphql", json={"query": query, "variables": variables}, headers=self._headers
        )
        if resp.status_code >= 400:
            raise _error_from(resp)
        body = resp.json()
        errors = body.get("errors") if isinstance(body, dict) else None
        if errors:
            first = errors[0] if isinstance(errors, list) and errors and isinstance(errors[0], dict) else {}
            kind = str(first.get("type") or "")
            status_code = 429 if kind == "RATE_LIMITED" else 404 if kind == "NOT_FOUND" else 422
            raise GitHubError(status_code, str(first.get("message") or "GraphQL error")[:300])
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict):
            raise GitHubError(502, "GraphQL response had no data")
        return data

    # -- endpoints -------------------------------------------------------
    def get_authenticated_user(self) -> dict[str, Any]:
        return self.get_json("/user")

    def list_accessible_repositories(self, max_items: int) -> list[dict[str, Any]]:
        """Repos this token can read. For a GitHub App user token this is the
        intersection of the user's access and the app's installations."""
        return list(
            self.paginate(
                "/user/repos",
                {"affiliation": "owner,collaborator,organization_member", "sort": "updated"},
                max_items=max_items,
            )
        )

    def get_repository_by_id(self, repo_id: int) -> dict[str, Any]:
        # /repositories/{id} survives renames and transfers.
        return self.get_json(f"/repositories/{int(repo_id)}")

    def get_languages(self, full_name: str) -> dict[str, int]:
        return self.get_json(f"/repos/{_repo(full_name)}/languages") or {}

    def list_branches(self, full_name: str, max_items: int) -> list[dict[str, Any]]:
        return list(self.paginate(f"/repos/{_repo(full_name)}/branches", max_items=max_items))

    def list_tags(self, full_name: str, max_items: int) -> list[dict[str, Any]]:
        return list(self.paginate(f"/repos/{_repo(full_name)}/tags", max_items=max_items))

    def list_releases(self, full_name: str, max_items: int) -> list[dict[str, Any]]:
        return list(self.paginate(f"/repos/{_repo(full_name)}/releases", max_items=max_items))

    def list_contributors(self, full_name: str, max_items: int) -> list[dict[str, Any]]:
        return list(self.paginate(f"/repos/{_repo(full_name)}/contributors", max_items=max_items))

    def get_branch(self, full_name: str, branch: str) -> dict[str, Any]:
        return self.get_json(f"/repos/{_repo(full_name)}/branches/{quote(branch, safe='')}")

    def get_tree(self, full_name: str, sha: str, recursive: bool = True) -> dict[str, Any]:
        params = {"recursive": "1"} if recursive else None
        return self.get_json(f"/repos/{_repo(full_name)}/git/trees/{_sha(sha)}", params)

    def get_blob(self, full_name: str, sha: str) -> bytes:
        data = self.get_json(f"/repos/{_repo(full_name)}/git/blobs/{_sha(sha)}")
        if not isinstance(data, dict) or data.get("encoding") != "base64":
            raise GitHubError(0, "unexpected blob encoding")
        return base64.b64decode(data.get("content", ""))

    # -- activity (read-only) -------------------------------------------------
    def list_commits(
        self, full_name: str, branch: str | None, since: str | None, max_items: int
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if branch:
            params["sha"] = branch
        if since:
            params["since"] = since
        return list(self.paginate(f"/repos/{_repo(full_name)}/commits", params, max_items=max_items))

    def get_commit(self, full_name: str, sha: str) -> dict[str, Any]:
        return self.get_json(f"/repos/{_repo(full_name)}/commits/{_sha(sha)}")

    def list_pulls_updated_since(self, full_name: str, since: str | None, max_items: int) -> list[dict[str, Any]]:
        """Pull requests sorted by last update (newest first), stopping at `since`."""
        out = []
        for pr in self.paginate(
            f"/repos/{_repo(full_name)}/pulls",
            {"state": "all", "sort": "updated", "direction": "desc"},
            max_items=max_items,
        ):
            if since and str(pr.get("updated_at") or "") < since:
                break
            out.append(pr)
        return out

    def list_issues_since(self, full_name: str, since: str | None, max_items: int) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"state": "all", "sort": "updated", "direction": "desc"}
        if since:
            params["since"] = since
        # The issues endpoint also returns pull requests; callers filter those out.
        return [
            i
            for i in self.paginate(f"/repos/{_repo(full_name)}/issues", params, max_items=max_items)
            if "pull_request" not in i
        ]

    def list_workflow_runs(self, full_name: str, since_date: str | None, max_items: int) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if since_date:
            params["created"] = f">={since_date}"
        url = f"/repos/{_repo(full_name)}/actions/runs"
        out: list[dict[str, Any]] = []
        for page in range(1, 11):
            data = self.get_json(url, {**params, "per_page": 100, "page": page}) or {}
            runs = data.get("workflow_runs", []) if isinstance(data, dict) else []
            out.extend(runs)
            if len(runs) < 100 or len(out) >= max_items:
                break
        return out[:max_items]
