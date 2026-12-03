"""Repository operations: index, commits, branches, merges, tags and recovery."""
from __future__ import annotations
import json, os, fnmatch, shutil, time
from pathlib import Path
from datetime import datetime, timezone
from .objects import ObjectStore
from .errors import RepositoryNotFound, PyVCSError, MergeConflict
from .diff import diff_lines

META = ".pyvcs"

def _json_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

class Repository:
    def __init__(self, path="."):
        self.worktree = Path(path).resolve()
        self.vcs = self.worktree / META
        if not (self.vcs / "HEAD").exists():
            raise RepositoryNotFound(f"No PyVCS repository found at {self.worktree}")
        self.store = ObjectStore(self.vcs)

    @classmethod
    def init(cls, path="."):
        worktree = Path(path).resolve()
        vcs = worktree / META
        if vcs.exists():
            raise PyVCSError("A .pyvcs repository already exists here")
        (vcs / "objects").mkdir(parents=True)
        (vcs / "refs" / "heads").mkdir(parents=True)
        (vcs / "refs" / "tags").mkdir(parents=True)
        (vcs / "HEAD").write_text("ref: refs/heads/main\n")
        (vcs / "index.json").write_text("{}")
        (vcs / "config.json").write_text(json.dumps({"version": 1}, indent=2))
        (vcs / "refs" / "heads" / "main").write_text("")
        return cls(worktree)

    def _index(self):
        return json.loads((self.vcs / "index.json").read_text())

    def _save_index(self, index):
        (self.vcs / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True))

    def _head_ref(self):
        value = (self.vcs / "HEAD").read_text().strip()
        return value[5:] if value.startswith("ref: ") else None

    def head(self):
        ref = self._head_ref()
        if ref:
            p = self.vcs / ref
            return p.read_text().strip() if p.exists() else ""
        return (self.vcs / "HEAD").read_text().strip()

    def current_branch(self):
        ref = self._head_ref()
        return ref.split("/")[-1] if ref else "(detached HEAD)"

    def _write_ref(self, ref, oid):
        p = self.vcs / ref
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(oid + "\n")

    def _read_commit(self, oid):
        if not oid:
            return None
        kind, raw = self.store.read(oid)
        if kind != "commit":
            raise PyVCSError(f"{oid} is not a commit")
        return json.loads(raw)

    def _read_tree(self, oid):
        if not oid:
            return {}
        kind, raw = self.store.read(oid)
        if kind != "tree":
            raise PyVCSError(f"{oid} is not a tree")
        return json.loads(raw)

    def _ignored(self, rel):
        patterns = [".pyvcs", ".git"]
        ignore = self.worktree / ".pyvcsignore"
        if ignore.exists():
            patterns += [x.strip() for x in ignore.read_text().splitlines()
                         if x.strip() and not x.strip().startswith("#")]
        return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(Path(rel).name, p)
                   or rel.startswith(p.rstrip("/") + "/") for p in patterns)

    def _walk_files(self):
        for p in self.worktree.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(self.worktree).as_posix()
            if not self._ignored(rel):
                yield rel, p

    def add(self, paths):
        index = self._index()
        for raw in paths:
            p = (self.worktree / raw).resolve()
            try:
                rel = p.relative_to(self.worktree).as_posix()
            except ValueError:
                raise PyVCSError("Cannot add files outside the repository")
            if not p.exists():
                raise PyVCSError(f"Path does not exist: {raw}")
            if p.is_dir():
                for child in p.rglob("*"):
                    if child.is_file():
                        child_rel = child.relative_to(self.worktree).as_posix()
                        if not self._ignored(child_rel):
                            oid = self.store.write("blob", child.read_bytes())
                            index[child_rel] = oid
            elif self._ignored(rel):
                continue
            else:
                index[rel] = self.store.write("blob", p.read_bytes())
        self._save_index(index)
        return index

    def _working_blobs(self):
        return {rel: self.store.write("blob", p.read_bytes()) for rel, p in self._walk_files()}

    def status(self):
        index = self._index()
        head_commit = self._read_commit(self.head())
        committed = self._read_tree(head_commit["tree"]) if head_commit else {}
        working = self._working_blobs()
        staged = {p: oid for p, oid in index.items() if committed.get(p) != oid}
        staged_deleted = [p for p in committed if p not in index]
        modified, untracked = [], []
        for p, oid in working.items():
            if p not in committed and p not in index:
                untracked.append(p)
            elif p in index and index[p] != oid:
                modified.append(p)
            elif p in committed and p not in index:
                modified.append(p)
        return {"branch": self.current_branch(), "staged": sorted(staged), "staged_deleted": sorted(staged_deleted),
                "modified": sorted(modified), "untracked": sorted(untracked)}

    def commit(self, message, author=None):
        if not message.strip():
            raise PyVCSError("Commit message cannot be empty")
        index = self._index()
        if not index:
            raise PyVCSError("Nothing staged. Use `pyvcs add` first.")
        parent = self.head()
        tree = self.store.write("tree", _json_bytes(index))
        author = author or os.environ.get("USER") or os.environ.get("USERNAME") or "unknown"
        now = datetime.now(timezone.utc).isoformat()
        payload = {"tree": tree, "parent": parent or None, "message": message,
                   "author": author, "timestamp": now}
        oid = self.store.write("commit", _json_bytes(payload))
        ref = self._head_ref()
        if ref:
            self._write_ref(ref, oid)
        else:
            (self.vcs / "HEAD").write_text(oid + "\n")
        return oid

    def log(self, limit=100):
        result, oid, seen = [], self.head(), set()
        while oid and oid not in seen and len(result) < limit:
            seen.add(oid)
            c = self._read_commit(oid)
            result.append({"id": oid, **c})
            oid = c.get("parent") or ""
        return result

    def branches(self):
        base = self.vcs / "refs" / "heads"
        return {p.name: p.read_text().strip() for p in base.iterdir() if p.is_file()}

    def branch(self, name):
        if not name or "/" in name or name.startswith("-"):
            raise PyVCSError("Invalid branch name")
        p = self.vcs / "refs" / "heads" / name
        if p.exists():
            raise PyVCSError(f"Branch already exists: {name}")
        head = self.head()
        if not head:
            raise PyVCSError("Cannot create a branch before the first commit")
        self._write_ref(f"refs/heads/{name}", head)

    def checkout(self, name):
        target_ref = f"refs/heads/{name}"
        target_path = self.vcs / target_ref
        if not target_path.exists():
            raise PyVCSError(f"Unknown branch: {name}")
        if self.status()["modified"] or self.status()["staged"] or self.status()["untracked"]:
            raise PyVCSError("Working tree is not clean; commit or move changes before checkout")
        commit = self._read_commit(target_path.read_text().strip())
        tree = self._read_tree(commit["tree"])
        current = {rel for rel, _ in self._walk_files()}
        for rel in current - set(tree):
            (self.worktree / rel).unlink(missing_ok=True)
        for rel, blob in tree.items():
            kind, data = self.store.read(blob)
            if kind != "blob": raise PyVCSError("Invalid blob in tree")
            dest = self.worktree / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        self._save_index(tree)
        (self.vcs / "HEAD").write_text(f"ref: {target_ref}\n")

    def _ancestors(self, oid):
        out, stack = set(), [oid] if oid else []
        while stack:
            cur = stack.pop()
            if cur and cur not in out:
                out.add(cur)
                c = self._read_commit(cur)
                stack.extend([x for x in (c.get("parent"), c.get("merge_parent")) if x])
        return out

    def merge_base(self, other_oid):
        ours = self.head()
        theirs_anc = self._ancestors(other_oid)
        cur = ours
        while cur:
            if cur in theirs_anc: return cur
            cur = self._read_commit(cur).get("parent")
        return None

    def merge(self, branch_name):
        if self.status()["modified"] or self.status()["staged"] or self.status()["untracked"]:
            raise PyVCSError("Merge requires a clean working tree")
        other_ref = self.vcs / "refs" / "heads" / branch_name
        if not other_ref.exists(): raise PyVCSError(f"Unknown branch: {branch_name}")
        ours_oid, theirs_oid = self.head(), other_ref.read_text().strip()
        if ours_oid == theirs_oid: return "Already up to date"
        base_oid = self.merge_base(theirs_oid)
        base_c = self._read_commit(base_oid) if base_oid else None
        ours_c, theirs_c = self._read_commit(ours_oid), self._read_commit(theirs_oid)
        base = self._read_tree(base_c["tree"]) if base_c else {}
        ours, theirs = self._read_tree(ours_c["tree"]), self._read_tree(theirs_c["tree"])
        merged, conflicts = {}, []
        for path in sorted(set(base) | set(ours) | set(theirs)):
            b, o, t = base.get(path), ours.get(path), theirs.get(path)
            if o == t: chosen = o
            elif o == b: chosen = t
            elif t == b: chosen = o
            else:
                conflicts.append(path)
                def txt(oid):
                    return self.store.read(oid)[1].decode("utf-8", errors="replace") if oid else ""
                content = ("<<<<<<< HEAD\n" + txt(o) + "\n=======\n" + txt(t) +
                           "\n>>>>>>> " + branch_name + "\n").encode()
                chosen = self.store.write("blob", content)
            if chosen: merged[path] = chosen
        for rel, _ in list(self._walk_files()):
            if rel not in merged: (self.worktree / rel).unlink(missing_ok=True)
        for rel, oid in merged.items():
            kind, data = self.store.read(oid)
            dest = self.worktree / rel; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)
        self._save_index(merged)
        if conflicts:
            return {"conflicts": conflicts, "message": "Resolve conflict markers, then add and commit."}
        tree = self.store.write("tree", _json_bytes(merged))
        payload = {"tree": tree, "parent": ours_oid, "merge_parent": theirs_oid,
                   "message": f"Merge branch '{branch_name}'", "author": "PyVCS",
                   "timestamp": datetime.now(timezone.utc).isoformat()}
        oid = self.store.write("commit", _json_bytes(payload))
        self._write_ref(self._head_ref(), oid)
        return oid

    def tag(self, name):
        if not self.head(): raise PyVCSError("Nothing to tag")
        p = self.vcs / "refs" / "tags" / name
        if p.exists(): raise PyVCSError("Tag already exists")
        p.write_text(self.head() + "\n")

    def reset(self, target):
        oid = self.resolve(target)
        c = self._read_commit(oid); tree = self._read_tree(c["tree"])
        self._restore_tree(tree)
        ref = self._head_ref()
        if ref: self._write_ref(ref, oid)
        else: (self.vcs / "HEAD").write_text(oid + "\n")
        self._save_index(tree)

    def revert(self, target):
        oid = self.resolve(target)
        c = self._read_commit(oid)
        parent = self._read_commit(c.get("parent")) if c.get("parent") else None
        previous = self._read_tree(parent["tree"]) if parent else {}
        self._restore_tree(previous)
        self._save_index(previous)
        return self.commit(f"Revert {oid[:7]}: {c['message']}")

    def _restore_tree(self, tree):
        for rel, _ in list(self._walk_files()):
            if rel not in tree: (self.worktree / rel).unlink(missing_ok=True)
        for rel, oid in tree.items():
            data = self.store.read(oid)[1]
            dest = self.worktree / rel; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(data)

    def resolve(self, value):
        if value in self.branches(): return self.branches()[value]
        tag = self.vcs / "refs" / "tags" / value
        if tag.exists(): return tag.read_text().strip()
        if value == "HEAD": return self.head()
        matches = [x for x in self.store.all_ids() if x.startswith(value)]
        for oid in matches:
            try:
                if self.store.read(oid)[0] == "commit": return oid
            except Exception: pass
        raise PyVCSError(f"Cannot resolve revision: {value}")

    def diff(self, path):
        index = self._index()
        if path not in index: raise PyVCSError(f"File is not staged: {path}")
        staged = self.store.read(index[path])[1].decode(errors="replace")
        head_c = self._read_commit(self.head())
        old_tree = self._read_tree(head_c["tree"]) if head_c else {}
        old = self.store.read(old_tree[path])[1].decode(errors="replace") if path in old_tree else ""
        return diff_lines(old, staged)

    def stats(self):
        commits = self.log(limit=100000)
        authors, churn, hot = {}, {}, {}
        previous = {}
        for c in reversed(commits):
            authors[c["author"]] = authors.get(c["author"], 0) + 1
            tree = self._read_tree(c["tree"])
            for p in set(previous) | set(tree):
                if previous.get(p) != tree.get(p):
                    churn[p] = churn.get(p, 0) + 1
            previous = tree
        return {"commit_count": len(commits), "authors": authors,
                "file_churn": churn, "hot_files": sorted(churn.items(), key=lambda x: x[1], reverse=True)[:10]}

    def fsck(self):
        checked, errors = 0, []
        for oid in self.store.all_ids():
            checked += 1
            try: self.store.read(oid)
            except Exception as exc: errors.append(f"{oid}: {exc}")
        return {"checked": checked, "errors": errors, "ok": not errors}
