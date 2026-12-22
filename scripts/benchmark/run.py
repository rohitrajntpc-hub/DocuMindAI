"""Run frozen fixtures through DocuMindAI's upload, extraction and findings APIs."""

import argparse
import hashlib
import json
import mimetypes
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

TERMINAL = {"needs_review", "confirmed", "approved", "rejected", "failed"}
RETRYABLE = {429, 502, 503, 504}


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class ApiError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"HTTP {status}")


class Client:
    def __init__(self, base, credentials):
        self.base = base.rstrip("/")
        self.credentials = credentials
        self.token = None
        self.lock = threading.Lock()
        self.local = threading.local()

    def session(self):
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
            self.local.session.trust_env = False
        return self.local.session

    def request(self, method, path, *, auth=True, attempts=4, **kwargs):
        for attempt in range(attempts):
            token = self.token
            headers = {"Authorization": f"Bearer {token}"} if auth and token else {}
            try:
                response = self.session().request(method, self.base + path, headers=headers,
                                                  timeout=(12, 35), **kwargs)
                if response.ok:
                    return response.json() if response.content else None
                if response.status_code == 401 and auth and token:
                    with self.lock:
                        if token == self.token:
                            self.login()
                    continue
                if response.status_code not in RETRYABLE or attempt == attempts - 1:
                    raise ApiError(response.status_code)
                delay = response.headers.get("Retry-After", "")
                time.sleep(min(60, max(2 ** attempt, int(delay) if delay.isdecimal() else 0)))
            except (requests.ConnectionError, requests.Timeout):
                if attempt == attempts - 1:
                    raise
                time.sleep(2 ** attempt)
        raise RuntimeError("Request retry limit reached")

    def login(self):
        result = self.request("POST", "/auth/login", auth=False, json=self.credentials)
        self.token = result["access_token"]


def configure(args, manifest_hash):
    config_file = args.output / "run.json"
    account_file = args.output / "local-account.json"
    if account_file.exists():
        credentials = read(account_file)
    else:
        credentials = {"email": f"benchmark-{secrets.token_hex(8)}@example.com",
                       "password": secrets.token_urlsafe(32)}
        save(account_file, credentials)
    api = Client(args.url, credentials)
    registration = api.request("POST", "/auth/register", auth=False, json=credentials)
    if registration["status"] != "ready":
        raise RuntimeError("This run needs a local instance with email-less signup enabled")
    api.login()
    profile = api.request("GET", "/auth/me")
    if len(profile["organizations"]) != 1 or profile["email"] != credentials["email"]:
        raise RuntimeError("Expected a dedicated, single-organization benchmark account")
    org_id = profile["organizations"][0]["id"]
    org = f"/organizations/{org_id}"
    config = {"url": args.url, "org_id": org_id, "manifest_sha256": manifest_hash,
              "requested_provider": args.provider}
    if config_file.exists() and read(config_file) != config:
        raise RuntimeError("Run settings or manifest differ. Use a fresh --output directory.")
    save(config_file, config)
    api.request("PUT", org + "/data-policy", json={"external_ai_enabled": args.provider == "gemini"})
    return api, org


def process(api, org, root, output, row, timeout, poll):
    state_path = output / "records" / f"{row['id']}.json"
    state = read(state_path) if state_path.exists() else {}
    if state.get("state") in {"complete", "pipeline_failed"}:
        return state
    start = state.get("started", time.time())
    record = {**state, "id": row["id"], "started": start, "state": "pending"}
    folder = org + "/documents"
    file = root / row["file"]
    name = file.name
    save(state_path, record)
    try:
        if not record.get("document_id"):
            if state:
                listing = api.request("GET", folder, params={"q": name, "limit": 10})
                matching = [item for item in listing["items"] if item["title"] == name]
                if len(matching) > 1:
                    raise RuntimeError("More than one matching upload")
                if matching:
                    record["document_id"] = matching[0]["id"]
            if not record.get("document_id"):
                mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
                with file.open("rb") as handle:
                    result = api.request("POST", folder, attempts=1,
                                         files={"file": (name, handle, mime)})
                record["document_id"] = result["id"]
            save(state_path, record)
        location = f"{folder}/{record['document_id']}"
        deadline = time.monotonic() + timeout
        while True:
            extraction = api.request("GET", location + "/extraction")
            if extraction["status"] in TERMINAL:
                record["extraction"] = extraction
                record["findings"] = api.request("GET", location + "/findings")
                record["state"] = "pipeline_failed" if extraction["status"] == "failed" else "complete"
                break
            if time.monotonic() >= deadline:
                record["state"] = "timeout"
                break
            time.sleep(poll)
    except ApiError as exc:
        record.update(state="api_error", error=str(exc))
    except (requests.ConnectionError, requests.Timeout) as exc:
        record.update(state="api_error", error=type(exc).__name__)
    record["seconds"] = round(time.time() - start, 3)
    save(state_path, record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("benchmark_data/manifest.json"))
    parser.add_argument("--output", type=Path, default=Path("benchmark_results"))
    parser.add_argument("--url", default="http://127.0.0.1:5173/api")
    parser.add_argument("--provider", choices=["local", "gemini"], required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--timeout", type=int, default=210)
    parser.add_argument("--poll", type=float, default=2)
    args = parser.parse_args()
    if urlparse(args.url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("Use the disposable benchmark organization on a loopback instance.")
    if not 1 <= args.workers <= 16:
        parser.error("Use between one and 16 workers")
    rows = read(args.manifest)
    payload_hash = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    root = args.manifest.parent.resolve()
    for row in rows:
        file = (root / row["file"]).resolve()
        if not file.is_relative_to(root) or hashlib.sha256(file.read_bytes()).hexdigest() != row["sha256"]:
            parser.error(f"Invalid path or mismatched document hash: {row['id']}")
    (args.output / "records").mkdir(parents=True, exist_ok=True)
    previous_run = args.output / "run.json"
    checkpoints = [args.output / "records" / f"{row['id']}.json" for row in rows]
    if previous_run.exists() and all(path.exists() for path in checkpoints):
        config = read(previous_run)
        if (config["manifest_sha256"], config["requested_provider"], config["url"]) != (
            payload_hash, args.provider, args.url,
        ):
            parser.error("Run settings or manifest differ. Use a fresh --output directory.")
        existing = [read(path) for path in checkpoints]
        if all(record["state"] in {"complete", "pipeline_failed"} for record in existing):
            completed = sum(record["state"] == "complete" for record in existing)
            gemini = sum(record.get("extraction", {}).get("provider") == "gemini" for record in existing)
            print(f"Reused {len(existing)} terminal checkpoints. Completed {completed}/{len(rows)}. Actual Gemini: {gemini}.")
            return int(completed != len(rows) or args.provider == "gemini" and gemini == 0)
    api, org = configure(args, payload_hash)

    def work(row):
        result = process(api, org, root, args.output, row, args.timeout, args.poll)
        print(row["id"], result["state"], result.get("extraction", {}).get("provider"),
              result.get("seconds"), flush=True)
        return result

    regular = [row for row in rows if not row.get("duplicate_of")]
    duplicates = [row for row in rows if row.get("duplicate_of")]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(work, regular))
        results.extend(pool.map(work, duplicates))
    completed = sum(row["state"] == "complete" for row in results)
    actual_gemini = sum(row.get("extraction", {}).get("provider") == "gemini" for row in results)
    print(f"Completed {completed}/{len(rows)}. Actual Gemini: {actual_gemini}.", flush=True)
    return int(completed != len(rows) or args.provider == "gemini" and actual_gemini == 0)


if __name__ == "__main__":
    raise SystemExit(main())
