import argparse, json, sys
from pathlib import Path
from .repository import Repository
from .errors import PyVCSError

def build_parser():
    p = argparse.ArgumentParser(prog="pyvcs", description="PyVCS — mini version control")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("init", "status", "log", "branch", "checkout", "merge", "tag", "fsck", "stats"):
        sp = sub.add_parser(name)
        if name == "init": sp.add_argument("path", nargs="?", default=".")
        if name == "log": sp.add_argument("--limit", type=int, default=20); sp.add_argument("--graph", action="store_true")
        if name == "branch": sp.add_argument("name", nargs="?")
        if name == "checkout": sp.add_argument("name")
        if name == "merge": sp.add_argument("branch")
        if name == "tag": sp.add_argument("name")
    sp = sub.add_parser("add"); sp.add_argument("paths", nargs="+")
    sp = sub.add_parser("commit"); sp.add_argument("-m", "--message", required=True); sp.add_argument("--author")
    sp = sub.add_parser("diff"); sp.add_argument("path")
    sp = sub.add_parser("reset"); sp.add_argument("target")
    sp = sub.add_parser("revert"); sp.add_argument("target")
    return p

def main():
    args = build_parser().parse_args()
    try:
        if args.command == "init":
            repo = Repository.init(args.path); print(f"Initialized PyVCS repository in {repo.vcs}"); return
        repo = Repository(".")
        cmd = args.command
        if cmd == "add": print("Staged:", ", ".join(repo.add(args.paths)))
        elif cmd == "commit": print("Created commit", repo.commit(args.message, args.author))
        elif cmd == "status": print(json.dumps(repo.status(), indent=2))
        elif cmd == "log":
            for i, c in enumerate(repo.log(args.limit)):
                print(("●" if i == 0 else "│") + f" {c['id'][:10]}  {c['message']}  ({c['author']})")
        elif cmd == "branch":
            if args.name: repo.branch(args.name); print("Created branch", args.name)
            else:
                for name in repo.branches(): print("* " if name == repo.current_branch() else "  ", name)
        elif cmd == "checkout": repo.checkout(args.name); print("Switched to", args.name)
        elif cmd == "merge": print(repo.merge(args.branch))
        elif cmd == "tag": repo.tag(args.name); print("Tagged", args.name)
        elif cmd == "diff": print(repo.diff(args.path))
        elif cmd == "reset": repo.reset(args.target); print("Reset to", args.target)
        elif cmd == "revert": print("Created revert commit", repo.revert(args.target))
        elif cmd == "stats": print(json.dumps(repo.stats(), indent=2))
        elif cmd == "fsck": print(json.dumps(repo.fsck(), indent=2))
    except PyVCSError as exc:
        print(f"pyvcs: error: {exc}", file=sys.stderr); raise SystemExit(1)

if __name__ == "__main__": main()
