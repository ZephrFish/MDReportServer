# MarkdownReportServer

> A tiny, zero-dependency web app for reviewing Markdown reports and their attachments, with one-click copy and a themed viewer.

![python](https://img.shields.io/badge/python-3.7%2B-blue)
![deps](https://img.shields.io/badge/dependencies-none%20(stdlib)-success)

Write your reports in Markdown, drop them in `data/`, and get a clean themed viewer with one-click **Copy All** and per-report **attachment downloads**. No framework, no build step, no `pip install` - just Python's standard library.

## Quickstart

```bash
git clone git@github.com:ZephrFish/MarkdownReportServer.git
cd MarkdownReportServer
python3 report_server.py
# -> Serving on http://0.0.0.0:1337  (data=./data, reports=./reports.json)
```

Open <http://localhost:1337/>. The bundled `example-finding` shows the layout. That's it - there is nothing to install.

## Features

- **Report switcher** - dropdown across all reports in `reports.json`.
- **Copy-paste workflow** - report rendered in a textarea; **Copy All** / **Select All** to paste anywhere.
- **Themes** - pick a colour theme (Dark, Light, Nord, Dracula, Solarized) from the toolbar; the choice is remembered.
- **Attachments** - per-report files served as downloads.
- **Live reload** - `reports.json` is re-read on every request; add/edit reports without a restart.
- **Zero dependencies** - pure Python stdlib, single file.

## Project structure

```
MarkdownReportServer/
├── report_server.py     # the whole app (stdlib only)
├── add_report.py        # helper: wire a .md (+ attachments) into data/ + reports.json
├── reports.json         # manifest: which reports + attachments to serve
├── data/                # report markdown + attachments (paths in reports.json resolve here)
│   └── example-finding/
│       ├── report.md
│       └── example_poc.py
├── README.md
└── .gitignore           # keeps private content (data/private/, *.local) out of git
```

## Configuration

All via environment variables - no config file to edit:

| Variable       | Default          | Description                                               |
|----------------|------------------|-----------------------------------------------------------|
| `HOST`         | `0.0.0.0`        | Bind address. Set `127.0.0.1` to listen on loopback only  |
| `PORT`         | `1337`           | Listen port                                               |
| `DATA_DIR`     | `./data`         | Base dir that relative report/attachment paths resolve to |
| `REPORTS_JSON` | `./reports.json` | Path to the report manifest                               |

```bash
HOST=127.0.0.1 PORT=8080 DATA_DIR=/srv/reports REPORTS_JSON=/srv/reports/reports.json python3 report_server.py
```

## Serving

**Foreground (dev):**

```bash
python3 report_server.py
```

**Background (quick):**

```bash
nohup python3 report_server.py > report_server.log 2>&1 &
```

**systemd (persistent):** create `/etc/systemd/system/markdown-report-server.service`:

```ini
[Unit]
Description=Markdown Report Server
After=network.target

[Service]
WorkingDirectory=/opt/MarkdownReportServer
Environment=HOST=127.0.0.1
Environment=PORT=1337
ExecStart=/usr/bin/python3 /opt/MarkdownReportServer/report_server.py
User=markdown-report
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now markdown-report-server
```

**Docker (optional):**

```bash
docker run --rm -p 1337:1337 -v "$PWD:/app" -w /app python:3-slim python3 report_server.py
```

## Themes

A theme picker sits in the toolbar. Available themes: **Dark** (default), **Light**, **Nord**, **Dracula**, **Solarized**. Your selection is stored in `localStorage`, so it persists across reports and reloads. No configuration needed.

## Adding a report

The quickest way is the helper, which copies your `.md` (and any attachments) into `data/<id>/` and adds/updates the matching `reports.json` entry for you:

```bash
python3 add_report.py report.md --label "My report title" --poc poc.py:"description" --poc evidence.txt:"notes"
```

It derives an `id` from the filename (override with `--id`) and is idempotent - re-running with the same id updates that entry.

Or do it by hand: drop your Markdown and attachment files under `data/<your-id>/`, then add an entry to `reports.json`:

```json
{
  "id": "my-report",
  "label": "Short label shown in the dropdown",
  "path": "my-report/report.md",
  "pocs": [
    { "filename": "poc.py", "path": "my-report/poc.py", "desc": "what it is" }
  ]
}
```

Reload the page - done. Paths are relative to `DATA_DIR` (absolute paths also work).

## Routes

| Route                            | Purpose                      |
|----------------------------------|------------------------------|
| `GET /`                          | Report viewer (first report) |
| `GET /?report=<id>`              | A specific report            |
| `GET /dl/<report_id>/<filename>` | Download an attachment        |

## Security note

Reports may contain sensitive content, so **do not commit private content to a public repo.** This project ships only the harmless `example-finding`; `.gitignore` excludes `data/private/`, `data/*.local/`, and `reports.local.json`. Keep sensitive reports there, or point `DATA_DIR` / `REPORTS_JSON` at an out-of-tree location.

The server has **no authentication**. It binds `0.0.0.0` by default for convenience; set `HOST=127.0.0.1` to restrict it to loopback, and only expose it on a trusted network. Attachments are served with `Content-Disposition: attachment` (never rendered inline).
