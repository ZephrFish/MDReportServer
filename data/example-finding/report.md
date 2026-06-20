# Example Report - Reflected XSS in /search

> This is a sample report shipped with MarkdownReportServer so the app runs out of the box.
> Replace `reports.json` and the files under `data/` with your own findings.

## Summary

The `q` parameter on `/search` is reflected into the HTML response without output encoding, allowing an
attacker to inject arbitrary HTML/JavaScript that executes in the victim's browser (reflected XSS).

## Steps to reproduce

1. Browse to `https://example.com/search?q=<script>alert(document.domain)</script>`
2. The payload is reflected unescaped and the script executes.

## Impact

Execution of attacker-controlled JavaScript in the victim's session (session theft, action on behalf of
the user, etc.).

## Recommended remediation

Context-aware output encoding of the `q` parameter when reflected into HTML.
