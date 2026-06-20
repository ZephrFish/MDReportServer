#!/usr/bin/env python3
"""MarkdownReportServer - copyable Markdown reports + attachment downloads, themed.

A tiny zero-dependency (stdlib only) web app for reviewing reports written in Markdown:
- pick a report from the dropdown, read/copy it from a textarea ("Copy All"),
- switch colour themes (Dark/Light/Nord/Dracula/Solarized; remembered in localStorage),
- download the attachments per report.

Reports are defined in reports.json (next to this script, or set REPORTS_JSON). File paths in reports.json
are resolved relative to the data directory (./data, or set DATA_DIR). Port defaults to 1337 (or set PORT).

    python3 report_server.py
    PORT=8080 DATA_DIR=/path/to/data python3 report_server.py
"""

import http.server
import socketserver
import json
import mimetypes
import os
import sys
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))


def _int_env(name, default):
    try:
        v = int(os.environ.get(name, str(default)))
    except ValueError:
        sys.exit(f"ERROR: {name} must be an integer (got {os.environ.get(name)!r})")
    return v


HOST = os.environ.get("HOST", "0.0.0.0")          # set HOST=127.0.0.1 to bind loopback only
PORT = _int_env("PORT", 1337)
if not 1 <= PORT <= 65535:
    sys.exit(f"ERROR: PORT must be 1-65535 (got {PORT})")
DATA_DIR = os.path.abspath(os.environ.get("DATA_DIR", os.path.join(HERE, "data")))
REPORTS_JSON = os.environ.get("REPORTS_JSON", os.path.join(HERE, "reports.json"))


def _resolve(p):
    """Resolve a report/poc path: absolute as-is, else relative to DATA_DIR."""
    return p if os.path.isabs(p) else os.path.join(DATA_DIR, p)


def load_reports():
    """Read + normalise the manifest. Always returns a list; never raises on bad config."""
    try:
        with open(REPORTS_JSON, encoding="utf-8") as f:
            reports = json.load(f)
        if not isinstance(reports, list):
            raise ValueError("reports.json must contain a JSON array of report objects")
    except Exception as e:
        print(f"WARN: could not load {REPORTS_JSON}: {e}", file=sys.stderr)
        return [{"id": "error", "label": f"Failed to load {REPORTS_JSON}: {e}",
                 "path": "", "pocs": []}]
    out = []
    for r in reports:
        if not isinstance(r, dict) or "id" not in r:
            print(f"WARN: skipping malformed report entry: {r!r}", file=sys.stderr)
            continue
        r.setdefault("label", r["id"])
        r["path"] = _resolve(r.get("path", ""))
        pocs = []
        for p in r.get("pocs", []) or []:
            if not isinstance(p, dict) or not p.get("filename") or not p.get("path"):
                print(f"WARN: skipping malformed poc in {r['id']}: {p!r}", file=sys.stderr)
                continue
            p["path"] = _resolve(p["path"])
            p.setdefault("desc", "")
            pocs.append(p)
        r["pocs"] = pocs
        out.append(r)
    return out


def _dl_key(report_id, filename):
    return f"{report_id}/{filename}"


def downloads_map(reports):
    """Map '<report_id>/<filename>' -> absolute path (namespaced to avoid cross-report collisions)."""
    d = {}
    for r in reports:
        for p in r.get("pocs", []):
            d[_dl_key(r["id"], p["filename"])] = p["path"]
    return d


def he(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def read_file(path):
    if not path:
        return "# No report file configured\n"
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as e:
        return f"# Error\n\n{e}"


def build_html(reports, active_id=None):
    if not reports:
        return "<h1>No reports configured</h1>"
    if active_id is None:
        active_id = reports[0]["id"]
    active = next((r for r in reports if r["id"] == active_id), reports[0])
    md_content = read_file(active["path"])

    opts = "".join(
        f'<option value="{he(r["id"])}"{"  selected" if r["id"] == active_id else ""}>{he(r["label"])}</option>\n'
        for r in reports
    )
    report_select = f'<select id="rsel" onchange="location=\'/?report=\'+this.value">{opts}</select>'

    if active.get("pocs"):
        dl_items = "".join(
            f'<a class="dl-btn" href="/dl/{he(active["id"])}/{he(p["filename"])}" download="{he(p["filename"])}">'
            f'<svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor">'
            f'<path d="M7.47 10.78a.75.75 0 0 0 1.06 0l3.75-3.75a.75.75 0 0 0-1.06-1.06L8.75 8.44V1.75a.75.75 0 0 0-1.5 0v6.69L4.78 5.97a.75.75 0 0 0-1.06 1.06l3.75 3.75Z"/>'
            f'<path d="M1.75 13a.75.75 0 0 0 0 1.5h12.5a.75.75 0 0 0 0-1.5H1.75Z"/>'
            f'</svg>'
            f'{he(p["filename"])} <span class="dl-desc">{he(p.get("desc",""))}</span></a>\n'
            for p in active["pocs"]
        )
        dl_bar = f'<div class="dl-bar"><span class="dl-label">Attachments:</span>{dl_items}</div>'
    else:
        dl_bar = '<div class="dl-bar"><span class="dl-none">No attachments for this report</span></div>'

    escaped = he(md_content)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Markdown Report Server</title>
<script>(function(){{try{{var t=localStorage.getItem('mrs-theme');if(t)document.documentElement.dataset.theme=t;}}catch(e){{}}}})();</script>
<style>
:root{{
  --bg:#0d1117;--bg2:#161b22;--bg3:#21262d;--border:#30363d;
  --text:#e6edf3;--text-dim:#8b949e;--text-faint:#7a828d;
  --accent:#58a6ff;--accent-bg:#1f3a5e;--accent-fg:#79c0ff;--accent-border:#388bfd;
  --green:#238636;--green2:#2ea043;
}}
[data-theme="light"]{{
  --bg:#ffffff;--bg2:#f6f8fa;--bg3:#eaeef2;--border:#d0d7de;
  --text:#1f2328;--text-dim:#656d76;--text-faint:#6e7781;
  --accent:#0969da;--accent-bg:#ddf4ff;--accent-fg:#0550ae;--accent-border:#54aeff;
  --green:#1f883d;--green2:#1a7f37;
}}
[data-theme="nord"]{{
  --bg:#2e3440;--bg2:#3b4252;--bg3:#434c5e;--border:#4c566a;
  --text:#eceff4;--text-dim:#d8dee9;--text-faint:#9aa7c0;
  --accent:#88c0d0;--accent-bg:#3b4a5a;--accent-fg:#8fbcbb;--accent-border:#5e81ac;
  --green:#a3be8c;--green2:#8fae78;
}}
[data-theme="dracula"]{{
  --bg:#282a36;--bg2:#21222c;--bg3:#343746;--border:#44475a;
  --text:#f8f8f2;--text-dim:#bd93f9;--text-faint:#8a98cf;
  --accent:#bd93f9;--accent-bg:#44475a;--accent-fg:#ff79c6;--accent-border:#bd93f9;
  --green:#50fa7b;--green2:#42e066;
}}
[data-theme="solarized"]{{
  --bg:#002b36;--bg2:#073642;--bg3:#0a4250;--border:#4e636a;
  --text:#eee8d5;--text-dim:#93a1a1;--text-faint:#839496;
  --accent:#42a5e3;--accent-bg:#0a4250;--accent-fg:#2aa198;--accent-border:#42a5e3;
  --green:#859900;--green2:#6f8000;
}}
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
     background:var(--bg);color:var(--text);display:flex;flex-direction:column;height:100vh}}
.topbar{{background:var(--bg2);border-bottom:1px solid var(--border);padding:0 20px;
         display:flex;align-items:center;gap:12px;flex-shrink:0}}
.logo{{font-weight:700;font-size:14px;color:var(--accent);padding:14px 16px 14px 0;
       border-right:1px solid var(--border);flex-shrink:0}}
#rsel{{background:var(--bg3);border:1px solid var(--border);color:var(--text);
       padding:6px 10px;border-radius:6px;font-size:13px;cursor:pointer;
       max-width:480px;flex:1;outline:none}}
#rsel:focus{{border-color:var(--accent)}}
#rsel option{{background:var(--bg2)}}
.toolbar{{background:var(--bg2);border-bottom:1px solid var(--border);padding:8px 20px;
          display:flex;align-items:center;gap:10px;flex-shrink:0}}
.btn{{background:var(--bg3);border:1px solid var(--border);color:var(--text);padding:5px 14px;
      border-radius:6px;font-size:12px;cursor:pointer;transition:background .15s}}
.btn:hover{{background:var(--border)}}
.btn.green{{background:#8957e5;border-color:#7c47d6;color:#fff}}
#themeSel{{background:var(--bg3);border:1px solid var(--border);color:var(--text);
          padding:5px 10px;border-radius:6px;font-size:12px;cursor:pointer;outline:none}}
#themeSel option{{background:var(--bg2)}}
.btn.green:hover{{background:#7c47d6}}
.hint{{font-size:11px;color:var(--text-dim);margin-left:4px}}
.dl-bar{{background:var(--bg);border-bottom:1px solid var(--bg3);padding:8px 20px;
         display:flex;align-items:center;gap:10px;flex-shrink:0;flex-wrap:wrap}}
.dl-label{{font-size:11px;color:var(--text-dim);white-space:nowrap}}
.dl-btn{{display:inline-flex;align-items:center;gap:6px;background:var(--bg3);
         border:1px solid var(--border);color:var(--text);padding:5px 12px;border-radius:6px;
         font-size:12px;text-decoration:none;transition:background .15s;white-space:nowrap}}
.dl-btn:hover{{background:var(--border)}}
.dl-desc{{color:var(--text-dim);font-size:11px}}
.dl-none{{font-size:11px;color:var(--text-faint);font-style:italic}}
.editor-wrap{{flex:1;display:flex;flex-direction:column;overflow:hidden;padding:16px 20px}}
textarea{{flex:1;width:100%;background:var(--bg2);border:1px solid var(--border);border-radius:6px;
          color:var(--text);font-family:'SFMono-Regular',Consolas,monospace;font-size:13px;
          line-height:1.65;padding:16px 20px;resize:none;outline:none;tab-size:2}}
textarea:focus{{border-color:var(--accent)}}
</style>
</head>
<body>
<div class="topbar">
  <div class="logo">Markdown Report Server</div>
  {report_select}
</div>
<div class="toolbar">
  <button class="btn green" onclick="copyAll(event)">Copy All</button>
  <button class="btn" onclick="selAll()">Select All</button>
  <select id="themeSel" onchange="setTheme(this.value)" title="Theme">
    <option value="dark">Dark</option>
    <option value="light">Light</option>
    <option value="nord">Nord</option>
    <option value="dracula">Dracula</option>
    <option value="solarized">Solarized</option>
  </select>
  <span class="hint">Copy All, then paste into your report editor.</span>
</div>
{dl_bar}
<div class="editor-wrap">
  <textarea id="md" spellcheck="false">{escaped}</textarea>
</div>
<script>
function copyAll(e){{
  navigator.clipboard.writeText(document.getElementById('md').value).then(()=>{{
    e.target.textContent='Copied!'; setTimeout(()=>e.target.textContent='Copy All',1600);
  }});
}}
function selAll(){{const t=document.getElementById('md');t.focus();t.select();}}
function setTheme(t){{document.documentElement.dataset.theme=t;try{{localStorage.setItem('mrs-theme',t);}}catch(e){{}}}}
window.addEventListener('load',()=>{{
  const cur=document.documentElement.dataset.theme||'dark';
  const ts=document.getElementById('themeSel'); if(ts) ts.value=cur;
  document.getElementById('md').focus();
}});
</script>
</body>
</html>"""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        reports = load_reports()          # reload per request: edit reports.json without restart

        if parsed.path.startswith("/dl/"):
            key = parsed.path[4:]                       # "<report_id>/<filename>"
            dmap = downloads_map(reports)
            if key not in dmap:
                self._send(404, b"Not found", "text/plain")
                return
            try:
                with open(dmap[key], "rb") as f:
                    data = f.read()
            except OSError:
                self._send(404, b"File not found on disk", "text/plain")
                return
            # sanitised basename for the download filename (no CR/LF/quote header injection)
            dl_name = os.path.basename(key).replace('"', "").replace("\r", "").replace("\n", "")
            mime = mimetypes.guess_type(dl_name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Disposition", f'attachment; filename="{dl_name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        qs = parse_qs(parsed.query)
        report_id = qs.get("report", [None])[0]
        html = build_html(reports, report_id).encode("utf-8")
        self._send(200, html, "text/html; charset=utf-8")

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    if not os.path.isdir(DATA_DIR):
        print(f"WARN: DATA_DIR does not exist: {DATA_DIR}", file=sys.stderr)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    socketserver.ThreadingTCPServer.daemon_threads = True
    try:
        httpd = socketserver.ThreadingTCPServer((HOST, PORT), Handler)
    except OSError as e:
        sys.exit(f"ERROR: cannot bind {HOST}:{PORT}: {e}")
    with httpd:
        print(f"Serving on http://{HOST}:{PORT}  (data={DATA_DIR}, reports={REPORTS_JSON})")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down.")


if __name__ == "__main__":
    main()
