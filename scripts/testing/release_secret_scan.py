"""Report credential-shaped locations without printing the matched content."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    re.compile(rb"(?<![\w-])(?:AIza[\w-]{35}|AQ\.[\w-]{32,}|sk-(?:proj-)?[\w-]{20,}|ghp_[A-Za-z0-9]{30,})(?![\w-])"),
    re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    re.compile(rb"\b(?:postgres(?:ql)?(?:\+\w+)?|mysql(?:\+\w+)?|redis(?:s)?|smtps?)://[^/\s:@]+:[^@/\s*]+@"),
    re.compile(rb"""(?ix)^\s*["']?(?:JWT_SECRET|SECRET_KEY|PASSWORD|POSTGRES_PASSWORD|
        BACKEND_POSTGRES_PASSWORD|SMTP_PASSWORD|SMTP_USERNAME)["']?\s*[:=]\s*
        (?:"(?P<dq>[^"\r\n]{6,})"|'(?P<sq>[^'\r\n]{6,})'|(?P<bare>[\w.@!+-]{6,})\s*(?:\#.*)?$)"""),
]
PLACEHOLDER = re.compile(rb"(?i)^(?:changeme|replace|example|placeholder|fixture|synthetic|test(?:-|_)|dummy|masked)")


def lines(payload):
    if b"\0" in payload[:4096]:
        for pattern in PATTERNS[:2]:
            for match in pattern.finditer(payload):
                yield payload.count(b"\n", 0, match.start()) + 1
        return
    for number, line in enumerate(payload.splitlines(), 1):
        for pattern in PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            if match.groupdict().get("bare") and b"=" not in line[:match.start("bare")]:
                continue
            literal = next((value for value in match.groups() if value is not None), None)
            if literal is None or not PLACEHOLDER.match(literal):
                yield number
                break


def command(*args):
    return subprocess.check_output(["git", *args])


def local_paths():
    for name in command("ls-files", "-c", "-o", "--exclude-standard", "-z").split(b"\0"):
        if name:
            yield Path(name.decode("utf-8", "surrogateescape"))
    for name in (".env", "logs", "benchmark_results", "test_corpus", "sample_data", "storage"):
        root = Path(name)
        if root.is_file():
            yield root
        if root.is_dir():
            yield from (path for path in root.rglob("*") if path.is_file())


def objects():
    objects = {}
    for entry in command("rev-list", "--objects", "--all", "--reflog").splitlines():
        oid, *name = entry.split(maxsplit=1)
        objects[oid] = name[0].decode("utf-8", "replace") if name else "<git metadata>"
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        for oid, name in objects.items():
            p.stdin.write(oid + b"\n")
            p.stdin.flush()
            _, kind, size = p.stdout.readline().split()
            data = p.stdout.read(int(size))
            p.stdout.read(1)
            if kind in {b"blob", b"commit", b"tag"}:
                yield name, data
        p.stdin.close()
        if p.wait():
            raise RuntimeError("Git object scan failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history-only", action="store_true")
    parser.add_argument("--fail-on-fixture-literals", action="store_true")
    parser.add_argument("--log")
    args = parser.parse_args()
    if args.log:
        matches = list(lines(sys.stdin.buffer.read()))
        for number in matches:
            print(f"{args.log}:{number}")
        return bool(matches)
    names = set()
    tracked = set(command("ls-files", "-z").decode("utf-8", "replace").split("\0"))
    tracked_matches = local_matches = 0
    if not args.history_only:
        for path in sorted(set(local_paths())):
            if not path.is_file():
                continue
            name = path.as_posix()
            for number in sorted(set(lines(path.read_bytes()))):
                print(f"working/{name}:{number}")
                local_matches += 1
                tracked_matches += name in tracked
    count = 0
    gated_history: set[tuple[str, int]] = set()
    for path, payload in objects():
        count += 1
        for number in lines(payload):
            location = (path, number)
            names.add(location)
            fixture = path.startswith(("backend/tests/", "frontend/e2e/")) or path.endswith((".test.tsx", ".test.ts"))
            if not fixture or args.fail_on_fixture_literals:
                gated_history.add(location)
            elif any(pattern.search(payload.splitlines()[number - 1]) for pattern in PATTERNS[:3]):
                gated_history.add(location)
    for path, number in sorted(names):
        print(f"history/{path}:{number}")
    print(f"Local locations: {local_matches}. Tracked locations: {tracked_matches}. "
          f"Git objects checked: {count}. History locations: {len(names)}.")
    print(f"Gate matches outside ordinary fixture literals: {len(gated_history)}.")
    return bool(gated_history or tracked_matches and not args.history_only)


if __name__ == "__main__":
    sys.exit(main())
