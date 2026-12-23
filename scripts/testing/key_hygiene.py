"""Count Gemini credential-shaped bytes without displaying credentials or matching lines."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PATTERN = re.compile(rb"(?<![A-Za-z0-9_-])(?:AIza[A-Za-z0-9_-]{35}|AQ\.[A-Za-z0-9_-]{32,})(?![A-Za-z0-9_-])")


def history():
    entries = subprocess.check_output(["git", "rev-list", "--objects", "--all", "--reflog"]).splitlines()
    objects = list(dict.fromkeys(entry.split(maxsplit=1)[0] for entry in entries))
    process = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    checked = matches = 0
    for oid in objects:
        process.stdin.write(oid + b"\n")
        process.stdin.flush()
        _, kind, size = process.stdout.readline().split()
        payload = process.stdout.read(int(size))
        process.stdout.read(1)
        if kind in {b"blob", b"commit", b"tag"}:
            checked += 1
            matches += bool(PATTERN.search(payload))
    process.stdin.close()
    if process.wait():
        raise RuntimeError("git cat-file failed")
    return checked, matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("roots", nargs="*", type=Path)
    args = parser.parse_args()
    if args.stdin:
        content = sys.stdin.buffer.read()
        matches = len(PATTERN.findall(content))
        print(f"Log bytes checked: {len(content)}; credential-shaped strings: {matches}")
        return bool(matches)
    paths = {path for root in args.roots for path in root.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts}
    local = sum(bool(PATTERN.search(path.read_bytes())) for path in paths)
    checked, archived = history()
    print(f"Local files checked: {len(paths)}; files with credential-shaped strings: {local}")
    print(f"Reachable Git blobs, commits and tags checked: {checked}; matching objects: {archived}")
    return bool(local or archived)


if __name__ == "__main__":
    sys.exit(main())
