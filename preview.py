"""Review a preview update or publish a previously reviewed source revision."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

SOURCE = "alibaba/compileflow"
SITE = "compileflow/compileflow.github.io"
LOCK = Path("source.lock.json")
WEBSITE = ".github/workflows/website-ci.yml"
WORKBENCH = ".github/workflows/workbench-ci.yml"


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path):
    return json.loads(output("gh", "api", "--hostname", "github.com", f"repos/{SOURCE}/{path}"))


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_runs(sha):
    # Only consider the latest run of each relevant workflow on this exact revision.
    result = api(f"actions/runs?branch=master&head_sha={sha}&per_page=100")
    require(result["total_count"] == len(result["workflow_runs"]), "Incomplete workflow results.")
    latest = {}
    for run in result["workflow_runs"]:
        if run["head_sha"] != sha or run["head_branch"] != "master":
            continue
        path = run["path"]
        if run["event"] != "push" and not (path in {WEBSITE, WORKBENCH} and run["event"] == "workflow_dispatch"):
            continue
        if path not in latest or run["run_number"] > latest[path]["run_number"]:
            latest[path] = run

    required = {WEBSITE, ".github/workflows/repository-hygiene.yml", ".github/workflows/codeql.yml"}
    missing = required - latest.keys()
    require(not missing, f"Missing source checks: {', '.join(sorted(missing))}")
    for path in required | {WORKBENCH}:
        run = latest.get(path)
        if run:
            require(run["status"] == "completed" and run["conclusion"] == "success",
                    f"Check pending or unsuccessful: {run['html_url']}")


def select(lock, approved):
    old = lock.get("commit", "")
    require(lock == {"repository": SOURCE, "channel": "preview", "commit": old}
            and re.fullmatch("[0-9a-f]{40}", old), "Expected a preview lock for CompileFlow.")
    sha = api("git/ref/heads/master")["object"]["sha"]
    require(re.fullmatch("[0-9a-f]{40}", sha), "Invalid upstream revision.")
    require(approved is None or approved == sha, "Upstream changed. Review the current master revision.")
    if sha == old:
        return None
    comparison = api(f"compare/{old}...{sha}?per_page=1")
    require(comparison["status"] == "ahead" and comparison["merge_base_commit"]["sha"] == old,
            "Preview updates must move forward. Review rollbacks separately.")
    check_runs(sha)
    return sha


def site_tip():
    require(output("git", "branch", "--show-current") == "main", "Check out the site main branch.")
    require(not output("git", "status", "--porcelain"), "Use a clean site checkout.")
    origin = output("git", "remote", "get-url", "--push", "--all", "origin")
    require(origin in {f"{prefix}{SITE}{suffix}" for prefix in ("https://github.com/", "git@github.com:")
                       for suffix in ("", ".git")}, "Unexpected site origin.")
    tip = output("git", "ls-remote", "--exit-code", origin, "refs/heads/main").split()[0]
    require(tip == output("git", "rev-parse", "HEAD"), "Update the site checkout first.")
    return tip


def publish(sha, tip, lock):
    require(api("git/ref/heads/master")["object"]["sha"] == sha, "Upstream advanced during verification.")
    require(site_tip() == tip and json.loads(LOCK.read_text()) == lock, "Site changed during verification.")
    LOCK.write_text(json.dumps(dict(lock, commit=sha), indent=2) + "\n")
    subprocess.run(["git", "commit", "--signoff", "-m", f"Publish preview {sha[:12]}", "--", str(LOCK)],
                   check=True)
    subprocess.run(["git", "push", "origin", "HEAD:refs/heads/main"], check=True)


def main():
    os.chdir(Path(__file__).resolve().parent)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", metavar="SHA", help="commit and push only this full, reviewed SHA")
    args = parser.parse_args()
    tip = site_tip() if args.publish else None
    lock = json.loads(LOCK.read_text())
    sha = select(lock, args.publish)
    if not sha:
        print("The local preview lock matches master.")
        return
    print(f"https://github.com/{SOURCE}/compare/{lock['commit']}...{sha}")
    if args.publish:
        publish(sha, tip, lock)
    else:
        print(f"After review, run python3 preview.py --publish {sha}")


if __name__ == "__main__":
    main()
