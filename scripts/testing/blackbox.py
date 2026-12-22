"""Exercise the local HTTP API with the roles enrolled through the browser UI."""

import argparse
import hashlib
import json
import mimetypes
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmark"))
from run import ApiError, Client, read, save  # noqa: E402
from score import evidence_match, match, MONEY  # noqa: E402

ROOT = Path("test_corpus")
URL = "http://127.0.0.1:15173/api"


def actors():
    setup = read(ROOT / "actors.json")
    roles = {}
    org = None
    for role, credentials in setup["actors"].items():
        client = Client(URL, credentials)
        client.login()
        profile = client.request("GET", "/auth/me")
        if role != "foreign":
            names = {"admin": "org_admin", "finance": "finance_manager"}
            member = next((item for item in profile["organizations"]
                           if item["name"] == setup["workspace"] and item["role"] == names.get(role, role)), None)
            if not member:
                raise RuntimeError(f"The UI did not enroll {role} in the QA workspace")
            if org and org != member["id"]:
                raise RuntimeError("The expected personas are not in the same workspace")
            org = member["id"]
        roles[role] = client
    if org is None:
        raise RuntimeError("The UI did not enroll the QA workspace")
    return roles, f"/organizations/{org}"


def response(client, method, path, **kwargs):
    try:
        return 200, client.request(method, path, **kwargs)
    except ApiError as error:
        return error.status, None


def assess(doc, extraction, findings):
    errors = []
    if extraction["document_type"] != doc["kind"]:
        errors.append("classification")
    fields = extraction.get("fields") or {}
    truth = doc.get("ground_truth", {})
    issues = []
    absent = []
    audited = []
    for key, actual in fields.items():
        if key == "line_items":
            continue
        if actual is not None:
            proof = actual.get("evidence") or {}
            if not proof.get("page") or not proof.get("snippet"):
                errors.append("missing_evidence")
            supported = evidence_match(proof, doc.get("reference_text"))
            if supported is not None:
                audited.append(supported)
                if not supported:
                    errors.append("evidence_not_in_reference")
        if key not in truth:
            continue
        expected = truth[key]
        if expected is None:
            absent.append(actual is None)
            if actual is not None:
                errors.append("invented_value")
        else:
            got = actual.get("value") if actual else None
            correct = match(key, expected, got, truth.get("currency") == "INR")
            if not correct:
                issues.append(key)
                if key in MONEY and got is not None:
                    errors.append("wrong_printed_money")
    if doc.get("fault") and doc["fault"] not in {issue["code"] for issue in findings.get("issues", [])}:
        errors.append("missed_validation")
    return sorted(set(errors)), absent, audited, issues


def process(doc, roles, org, output, prefix):
    checkpoint = output / (doc["id"] + ".json")
    if checkpoint.exists():
        state = read(checkpoint)
        if state.get("sha256") != doc["sha256"]:
            raise RuntimeError("Checkpoint input hash mismatch")
        if state.get("terminal"):
            return state
    else:
        state = {"id": doc["id"], "sha256": doc["sha256"], "started": time.time()}
    accountant = roles["accountant"]
    endpoint = org + "/documents"
    file = ROOT / doc["file"]
    if hashlib.sha256(file.read_bytes()).hexdigest() != doc["sha256"]:
        raise RuntimeError("Corpus input changed")
    name = prefix + file.name
    expected = doc.get("expected")
    save(checkpoint, state)
    try:
        if "document_id" not in state:
            if not expected:
                candidates = accountant.request("GET", endpoint, params={"q": name})["items"]
                seen = next((item for item in candidates if item["title"] == name), None)
                if seen:
                    state["document_id"] = seen["id"]
            if "document_id" not in state:
                with file.open("rb") as handle:
                    status, payload = response(accountant, "POST", endpoint, attempts=1,
                        files={"file": (name, handle, mimetypes.guess_type(name)[0] or "application/octet-stream")})
                state["upload_http"] = 201 if payload else status
                if not payload:
                    state["errors"] = [] if expected and status in {400, 413, 415, 422} else ["upload_error"]
                    state["terminal"] = True
                    return state
                state["document_id"] = payload["id"]
                save(checkpoint, state)
        path = endpoint + "/" + state["document_id"]
        deadline = time.monotonic() + 220
        while time.monotonic() < deadline:
            extraction = accountant.request("GET", path + "/extraction")
            if extraction["status"] not in {"queued", "processing"}:
                break
            time.sleep(2)
        else:
            state["errors"] = ["timeout"]
            return state
        state["extraction"] = extraction
        findings = accountant.request("GET", path + "/findings")
        state["findings"] = findings
        if expected:
            clean_rejection = (
                expected == "pipeline_reject"
                and extraction["status"] == "failed"
                and extraction.get("outcome") in {"invalid_pdf", "encrypted_pdf"}
            )
            state["errors"] = [] if clean_rejection else ["invalid_accepted"]
        elif extraction["status"] == "failed":
            state["errors"] = ["pipeline_failure"]
        else:
            state["errors"], state["null_checks"], state["evidence_checks"], state["wrong_fields"] = assess(doc, extraction, findings)
        if extraction["status"] == "approved":
            state["errors"].append("unexpected_auto_approval")
        restricted = {}
        foreign = roles["foreign"]
        viewer = roles["viewer"]
        check = {
            "foreign_document": (foreign,"GET",path,{}),
            "foreign_invoice": (foreign,"GET",org + "/invoices/" + state["document_id"] + "/lines",{}),
            "foreign_download": (foreign,"POST",path + "/versions/1/download-ticket",{}),
            "viewer_approve": (viewer,"POST",path+"/review/decision",{"json":{"action":"approve"}}),
            "viewer_edit": (viewer,"PUT",path+"/review/fields",{"json":{"fields":{"total":"5.00"}}}),
            "viewer_delete": (viewer,"DELETE",path,{}),
        }
        for category,(client,method,route,options) in check.items():
            restricted[category] = response(client,method,route,**options)[0]
        state["access"] = restricted
        state["terminal"] = True
        return state
    except Exception as problem:
        state["errors"] = ["request_exception:" + type(problem).__name__]
        return state
    finally:
        state["seconds"] = round(time.time() - state["started"], 2)
        save(checkpoint, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--output", type=Path, default=ROOT/"observations")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--load", action="store_true")
    parser.add_argument("--prefix")
    parser.add_argument("--manifest", type=Path, default=ROOT/"manifest.json")
    args = parser.parse_args()
    roles, org = actors()
    docs = read(args.manifest)
    if args.load:
        docs = [doc for doc in docs if not doc.get("expected")]
    docs = docs[:args.limit]
    args.output.mkdir(parents=True, exist_ok=True)
    metadata = args.output / "run.json"
    scope = {"workspace": org, "corpus_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest()}
    if metadata.exists() and read(metadata) != scope:
        raise RuntimeError("Use a separate output folder for a different workspace or corpus")
    save(metadata, scope)
    checks = {}
    for route in ("/invoices","/reports/invoices/csv","/reports/invoices/pdf","/audit"):
        checks[route] = response(roles["foreign"],"GET",org + route)[0]
    save(args.output / "tenant-checks.json", checks)

    started = time.monotonic()
    def work(doc):
        prefix = args.prefix or ("load-" if args.load else "corpus-")
        state = process(doc, roles, org, args.output, prefix)
        print(doc["id"], state.get("upload_http"), state.get("errors"), state.get("seconds"), flush=True)
        return state

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        completed = list(pool.map(work, docs))
    save(args.output / "timing.json", {"wall_seconds": round(time.monotonic() - started, 2), "workers": args.workers, "total": len(completed)})

if __name__ == "__main__":
    main()
