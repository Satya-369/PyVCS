"""Local Flask dashboard for a PyVCS repository."""
from pathlib import Path
from flask import Flask, jsonify, render_template_string
from .repository import Repository
from .errors import RepositoryNotFound, PyVCSError

PAGE = r"""
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PyVCS — Lavender Control</title>
<style>
:root{--bg:#111016;--panel:rgba(39,34,49,.72);--line:rgba(185,165,232,.18);--lav:#b9a5e8;--muted:#a49bad;--text:#f1edf7;--green:#9dd6bd}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#332842 0,transparent 38%),radial-gradient(ellipse at 90% 10%,#28233b 0,transparent 32%),var(--bg);color:var(--text);font:14px Inter,ui-sans-serif,system-ui;min-height:100vh}
.wrap{max-width:1180px;margin:auto;padding:34px 22px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:28px}
.brand{font-size:26px;font-weight:750;letter-spacing:-1px}.brand span{color:var(--lav)}.sub{color:var(--muted);margin-top:5px}
.pill{border:1px solid var(--line);border-radius:99px;padding:9px 14px;color:var(--lav);background:#211c2b}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:19px;padding:20px;backdrop-filter:blur(18px);box-shadow:0 12px 45px #0003;transition:transform .25s,border-color .25s,box-shadow .25s}
.panel:hover{transform:translateY(-3px);border-color:#a88bdd66;box-shadow:0 16px 48px #0005,0 0 22px #9b7bd51c}
.metric{font-size:30px;font-weight:750;letter-spacing:-1px;margin-top:9px}.label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:1.2px}
.columns{display:grid;grid-template-columns:1.35fr 1fr;gap:14px;margin-top:14px}.section-title{font-size:16px;font-weight:700;margin-bottom:16px}
.commit{display:grid;grid-template-columns:18px 1fr;gap:12px;padding:12px 0;border-bottom:1px solid #ffffff0c}.dot{width:9px;height:9px;background:var(--lav);border-radius:50%;margin-top:5px;box-shadow:0 0 12px #b9a5e8}
.hash{font:11px ui-monospace;color:var(--lav)}.message{font-weight:600;margin:3px 0}.meta{font-size:12px;color:var(--muted)}
.branch{display:inline-block;padding:7px 10px;border-radius:9px;background:#8d76b31a;border:1px solid var(--line);margin:4px;color:#d8c9f5}
.row{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid #ffffff0c}.ok{color:var(--green)}.empty{color:var(--muted);padding:18px 0}
.footer{color:#756e80;text-align:center;margin:24px 0 8px;font-size:12px}
@media(max-width:760px){.grid{grid-template-columns:repeat(2,1fr)}.columns{grid-template-columns:1fr}.wrap{padding:22px 14px}.brand{font-size:22px}}
@media(max-width:420px){.grid{grid-template-columns:1fr 1fr}.metric{font-size:25px}}
</style></head><body><main class="wrap">
<header class="top"><div><div class="brand">Py<span>VCS</span></div><div class="sub">Version control, reimagined.</div></div><div class="pill">● LOCAL REPOSITORY</div></header>
<section class="grid">
<div class="panel"><div class="label">Commits</div><div class="metric" id="commits">—</div></div>
<div class="panel"><div class="label">Branches</div><div class="metric" id="branches">—</div></div>
<div class="panel"><div class="label">Tracked files</div><div class="metric" id="files">—</div></div>
<div class="panel"><div class="label">Object health</div><div class="metric ok" id="health">—</div></div>
</section>
<section class="columns">
<div class="panel"><div class="section-title">Commit timeline <span style="color:var(--muted);font-size:11px;font-weight:400">/ newest first</span></div><div id="timeline"></div></div>
<div class="panel"><div class="section-title">Branches</div><div id="branch-list"></div><div class="section-title" style="margin-top:24px">Working tree</div><div id="status"></div></div>
</section><div class="footer">PYVCS • OBSIDIAN LAVENDER • Refreshes automatically every 10 seconds</div></main>
<script>
async function load(){try{const d=await(await fetch('/api/overview')).json();
for(const [id,v] of Object.entries({commits:d.stats.commit_count,branches:d.branches.length,files:d.files,health:d.fsck.ok?'Healthy':'Issues'}))document.getElementById(id).textContent=v;
document.getElementById('timeline').innerHTML=d.log.length?d.log.map(c=>`<div class="commit"><div class="dot"></div><div><div class="hash">${c.id.slice(0,12)}</div><div class="message">${esc(c.message)}</div><div class="meta">${esc(c.author)} · ${new Date(c.timestamp).toLocaleString()}</div></div></div>`).join(''):'<div class="empty">No commits yet. Create your first commit in the terminal.</div>';
document.getElementById('branch-list').innerHTML=d.branches.map(b=>`<span class="branch">${b===d.current?'✦ ':''}${esc(b)}</span>`).join('')||'<div class="empty">No branches</div>';
const s=d.status;const rows=[['Staged',s.staged.length+s.staged_deleted.length],['Modified',s.modified.length],['Untracked',s.untracked.length]];
document.getElementById('status').innerHTML=rows.map(([k,v])=>`<div class="row"><span>${k}</span><b>${v}</b></div>`).join('');
}catch(e){document.getElementById('timeline').textContent='Unable to load repository data.'}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
load();setInterval(load,10000);
</script></body></html>
"""

def create_app(repo_path="."):
    app = Flask(__name__)
    @app.get("/")
    def home():
        return render_template_string(PAGE)
    @app.get("/api/overview")
    def overview():
        try:
            repo = Repository(repo_path)
            log = repo.log(12)
            tracked = set()
            for c in repo.log(limit=100000):
                tracked.update(repo._read_tree(c["tree"]).keys())
            return jsonify({"stats": repo.stats(), "branches": sorted(repo.branches()),
                            "current": repo.current_branch(), "files": len(tracked),
                            "fsck": repo.fsck(), "log": log, "status": repo.status()})
        except (RepositoryNotFound, PyVCSError) as exc:
            return jsonify({"error": str(exc)}), 400
    return app

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Run the PyVCS local dashboard")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    create_app(args.repo).run(host=args.host, port=args.port, debug=False)

if __name__ == "__main__": main()
