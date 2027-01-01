# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

If you discover a security issue in `html-deck-to-pdf` (for example, path traversal in font localization, command/argument injection in browser invocation, or unsafe handling of untrusted HTML/PDF inputs), please report it privately rather than opening a public issue.

- **Contact**: `supereric918@gmail.com`
- **Include**: a minimal reproduction, affected version/platform, and expected impact.
- **Response target**: acknowledgment within 72 hours, with a fix or mitigation plan once confirmed.

## Scope Notes

`html-deck-to-pdf` passes local HTML files to headless Chromium / `chrome-headless-shell` and PDF files to Poppler's `pdftotext`. Only render and lint documents from sources you trust, or run Chromium inside an isolated container when processing untrusted HTML.
