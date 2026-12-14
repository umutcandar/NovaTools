# NovaTools

NovaTools is a multilingual web utility project under development.

## Current verified local milestone: V32

- 125-tool catalog; 124 browser-only tools in the static preview and Office to PDF available in full local mode. See `V21.md`–`V32.md` for the milestone history.
- V31/V32 add PDF/Word conversion quality improvements (editable reconstruction, positioned text, batch conversion, PDF/A-2b candidate export) in the development-only document studio. See `V32.md`.
- Ten UI languages, with detailed translations still incomplete.
- Advanced PDF, Office, media and OCR engines are local-development only.
- No public deployment, advertising or analytics is enabled.

## Repository status

The complete V32 source, PDF and Office engines, tests and release configuration are imported in this repository. Do not deploy this repository as-is from the repository root, and do not expose the local conversion server (`server.py`) to a public network. Release checks must pass first; see `DEPLOY.md` for the deployment gate and `V20.md` for the V20 release sequence.

The public hosting target is the generated static `public/` directory, never the repository root or the local conversion server.

## Local preview

- Static preview (124 tools, noindex): `bash ONIZLEME-BASLAT.command`
- Full local preview (125 tools, localhost only): `bash TAM-ONIZLEME.command` — requires the local conversion engines (LibreOffice, FFmpeg, Tesseract and, for HEIC, libheif utilities including an HEVC decoder such as `libheif-plugin-libde265` on Ubuntu). Do not publish this mode.
- Render preview build: `bash render-build.sh` generates the static `public/` directory and runs the offline preflight audit.

## Tests

```sh
pip install -r requirements-test.txt
python -m unittest discover -s tests -v
node --test tests/*.cjs
```

Browser tests additionally need Playwright Chromium; CI (`.github/workflows/qa.yml`) runs the full suite.

## License note

See `LICENSE-REVIEW.md`. No license is granted by the absence of a `LICENSE` file in this repository; review the component inventory and third-party notices (`release/THIRD-PARTY.txt`) before any redistribution or commercial deployment.
