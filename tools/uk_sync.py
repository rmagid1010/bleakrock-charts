"""Copy the latest chart data from the upstream project and convert it to UK designators.

    python tools/uk_sync.py            # fetch upstream main, write changed files
    python tools/uk_sync.py --check    # exit 1 if upstream has newer data

The upstream project (RISCfuture/bleakrock-charts) extracts the island from the
game and publishes its atlas data and route definitions in the repository.
This tool copies only that *data*, at one pinned upstream commit, so the UK
generator in this repository can regenerate the charts, planner and AIP in UK
style. Code changes upstream are merged by hand (see docs/uk-site.md).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "RISCfuture/bleakrock-charts"
BRANCH = "main"
STAMP = ROOT / "src" / "bleakrock_charts" / "data" / "upstream.json"
FILES = [
    "site/map/features.json",
    "site/map/profile-terrain.bin",
    "site/map/survey.json",
    "src/bleakrock_charts/data/airways.json",
    "src/bleakrock_charts/data/reporting-points.json",
    "src/bleakrock_charts/data/terminal.json",
    "src/bleakrock_charts/data/airport_remarks.json",
    "src/bleakrock_charts/data/published-approaches.json",
]
# UK domestic non-RNAV routes used W designators where the US uses Victor.
VICTOR = re.compile(r"\bV(1[1-7])\b")


def ukify(path, data):
    """Apply the UK designator renames to a text data file."""
    if path.endswith(".bin"):
        return data
    return VICTOR.sub(r"W\1", data.decode("utf-8")).encode("utf-8")


def request(url):
    headers = {"User-Agent": "bleakrock-uk-sync"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(
        urllib.request.Request(url, headers=headers), timeout=60
    ) as r:
        return r.read()


def latest_commit(upstream=UPSTREAM, branch=BRANCH):
    """The branch head: git ls-remote needs no API token; the API is a fallback."""
    try:
        out = subprocess.run(
            [
                "git",
                "ls-remote",
                f"https://github.com/{upstream}",
                f"refs/heads/{branch}",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout.split()
        if out:
            return out[0], None
    except (OSError, subprocess.SubprocessError):
        pass
    info = json.loads(
        request(f"https://api.github.com/repos/{upstream}/commits/{branch}")
    )
    return info["sha"], info["commit"]["committer"]["date"]


def current_stamp():
    if STAMP.exists():
        return json.loads(STAMP.read_text(encoding="utf-8"))
    return {}


def sync(upstream=UPSTREAM, branch=BRANCH, sha=None, root=ROOT, check=False):
    """Return the list of files that differ from upstream (written unless ``check``)."""
    date = None
    if sha is None:
        sha, date = latest_commit(upstream, branch)
    changed = []
    for name in FILES:
        data = ukify(
            name, request(f"https://raw.githubusercontent.com/{upstream}/{sha}/{name}")
        )
        target = Path(root) / name
        if not target.exists() or target.read_bytes() != data:
            changed.append(name)
            if not check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    if changed and not check:
        stamp = {
            "repository": upstream,
            "branch": branch,
            "commit": sha,
            "committed": date,
        }
        (Path(root) / STAMP.relative_to(ROOT)).write_text(
            json.dumps(stamp, indent=2) + "\n", encoding="utf-8"
        )
    return sha, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--upstream", default=UPSTREAM)
    parser.add_argument("--branch", default=BRANCH)
    parser.add_argument(
        "--commit", help="sync this upstream commit instead of the branch head"
    )
    parser.add_argument(
        "--check", action="store_true", help="report only; exit 1 if newer"
    )
    args = parser.parse_args()
    sha, changed = sync(args.upstream, args.branch, args.commit, check=args.check)
    print(f"Upstream {args.upstream}@{sha[:12]}: {len(changed)} data file(s) differ")
    for name in changed:
        print("  " + name)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"changed={'true' if changed else 'false'}\ncommit={sha}\n")
    if args.check and changed:
        sys.exit(1)


if __name__ == "__main__":
    main()
