"""Retry one time the Gemini benchmark documents that fell back to local extraction."""
import argparse
import hashlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from run import ApiError, Client, TERMINAL, read, save  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("first", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    run = read(args.first / "run.json")
    if (run["requested_provider"] != "gemini" or urlparse(run["url"]).hostname != "127.0.0.1"
            or run["manifest_sha256"] != hashlib.sha256(args.manifest.read_bytes()).hexdigest()):
        parser.error("Expected a matching isolated loopback Gemini benchmark")
    api = Client(run["url"], read(args.first / "local-account.json"))
    api.login()
    organization = run["org_id"]
    profile = api.request("GET", "/auth/me")
    if [group["id"] for group in profile["organizations"]] != [organization]:
        parser.error("Expected the original isolated benchmark organization")
    args.output.mkdir(parents=True, exist_ok=True)
    save(args.output / "run.json", run)
    (args.output / "records").mkdir(exist_ok=True)
    (args.output / "retries").mkdir(exist_ok=True)

    def retry(doc):
        original = read(args.first / "records" / (doc["id"] + ".json"))
        out = args.output / "records" / (doc["id"] + ".json")
        if out.exists():
            return
        extraction = original.get("extraction") or {}
        if extraction.get("provider") != "local" or extraction.get("outcome") != "provider_unavailable":
            save(out, original)
            return
        base = f"/organizations/{organization}/documents/{original['document_id']}"
        choice = original
        outcome = {"state": "timeout"}
        try:
            api.request("POST", base + "/review/reprocess", attempts=1)
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                current = api.request("GET", base + "/extraction")
                if current["status"] in TERMINAL:
                    outcome = current
                    if current.get("provider") == "gemini" and current["status"] != "failed":
                        choice = {**original, "extraction": current,
                                  "findings": api.request("GET", base + "/findings")}
                    break
                time.sleep(2)
        except ApiError as error:
            outcome = {"state": "api_error", "status": error.status}
        save(args.output / "retries" / (doc["id"] + ".json"), outcome)
        save(out, choice)
        print(doc["id"], outcome.get("provider"), outcome.get("outcome"), flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(retry, read(args.manifest)))


if __name__ == "__main__":
    main()
