# PyVCS — Version control, reimagined

A learning-focused mini version-control system written in Python. It has a SHA-256 content-addressable object store, compressed objects, a staging index, commits, branches, checkout, LCS line diff, three-way merge, tags, reset/revert, integrity checking, statistics, a CLI, and a local glass-style lavender dashboard.

> **Scope note:** PyVCS is an educational local tool, not a drop-in replacement for Git. It currently uses linear first-parent `log`, supports text-oriented merge conflict markers, and does not implement stash, blame, delta compression, remote collaboration, or full Git-compatible ignore syntax.

## Requirements

- Python 3.10+
- Flask 3+
- pytest (for tests)

## Install

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -e .
pip install pytest
```

## Quick start

Run inside a folder you want to version:

```bash
pyvcs init
echo "print('hello')" > main.py
pyvcs add main.py
pyvcs status
pyvcs commit -m "Initial commit"
pyvcs log --graph
```

More commands:

```bash
pyvcs branch feature-login
pyvcs checkout feature-login
pyvcs add .
pyvcs commit -m "Add login feature"
pyvcs checkout main
pyvcs merge feature-login
pyvcs tag v1.0
pyvcs stats
pyvcs fsck
pyvcs diff main.py
pyvcs reset HEAD
pyvcs revert <commit-id>
```

`reset` moves the current branch pointer and restores the working tree. It is destructive to uncommitted work. `revert` creates a new commit containing the target commit's parent snapshot; use it carefully and only on a clean, staged state.

## Dashboard

From the repository root:

```bash
python -m pyvcs.dashboard
```

Open http://127.0.0.1:5000. The dashboard is read-only; perform repository changes using the CLI. For a different repository:

```bash
python -m pyvcs.dashboard --repo /path/to/project --port 5001
```

## Ignore files

Create `.pyvcsignore` in the repository root. One pattern per line:

```text
__pycache__
*.pyc
.venv
.env
build/
```

This is a deliberately small glob-style ignore implementation.

## Tests

```bash
pytest -q
```

## How it works

### Object store

Each object is encoded as:

`<type> <byte-length>\0<payload>`

Its SHA-256 digest is its object ID. The encoded bytes are zlib-compressed and stored at:

`.pyvcs/objects/ab/cdef...`

Identical content produces the same object ID, so storage is content-addressable.

### Three object types

- **blob** — exact file bytes.
- **tree** — JSON mapping relative file paths to blob IDs.
- **commit** — JSON containing a tree ID, parent commit, author, timestamp, and message. Merge commits also record `merge_parent`.

### Index and commit flow

`add` writes file content as blobs and records their IDs in `.pyvcs/index.json`. `commit` serializes the index into a tree, writes a commit object, then updates the current branch reference.

### Branches

A branch is a small text file containing a commit ID under `.pyvcs/refs/heads/`. `HEAD` either points to a branch reference or stores a detached commit ID.

### Merge

PyVCS finds a common ancestor by walking the commit parent graph, then compares base/ours/theirs for each path. If both sides changed the same path differently, it writes standard conflict markers. Resolve the file manually, run `pyvcs add <file>`, then `pyvcs commit -m "Resolve merge"`.

### LCS diff

The diff engine builds a dynamic-programming table for the longest common subsequence of lines, then walks the table to identify unchanged, removed, and added lines. Complexity is O(n × m) time and memory for n and m lines.

### fsck and stats

`fsck` decompresses every object, validates its header/length and recomputes its SHA-256. `stats` traverses commits and counts commits by author and file changes across snapshots.

## Important limitations

- No remote/network operations.
- No file permission or symlink tracking.
- The dashboard is read-only and intended for local use.
- Merge conflict handling is text-based; binary files should not be merged.
- `log` follows first parents, so merge history is not rendered as a full DAG graph.
- `reset` is intentionally a simple hard reset and may discard uncommitted edits.
- Ignore patterns are basic glob patterns, not the complete `.gitignore` specification.
- Stash, blame, delta compression and interactive conflict UI are future extensions.
