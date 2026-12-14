# Deployment gate
See V11.md for local setup. Do not expose server.py to a public network. Static-only hosting cannot run server routes. Production requires isolated workers without network access, CPU/memory/disk/time limits, MIME/content validation, abuse prevention, rate controls, TLS, license review, dependency locking and audit. Use a real verified domain before generating canonical URLs and sitemap. Preview robots.txt and noindex intentionally block indexing. No analytics or advertising active. GitHub CI prepared but not executed remotely. Search Console and AdSense require account ownership and approval. See V11.md for known constraints and test results.

V12: See V12.md. Run the offline browser and catalog checks before staging. Production deployment remains blocked.

V14: see V14.md for the 92-tool static preview and opt-in publish builder. The manual workflow packages an artifact; it does not deploy. Actual ownership, contact/legal review, live HTTPS and consent checks remain required.

V15: 95 static tools, 30 held back; see V15.md. Run release/preflight.py after building, and tests/v15_browser.py before release.

V16: See V16.md. Run GITHUB-BASLAT.command on owner Mac to initialize a fresh private repository. Render preview build: `bash render-build.sh`, publish directory `public`; no indexing, ads or backend. Configure/verify headers on actual hosting provider. Do not expose development server.

V17: see V17.md. Run `bash ONIZLEME-BASLAT.command` for the local static preview, `bash GITHUB-BASLAT.command` for private repository initialization, and review `render.yaml` as a new Render Blueprint. `bash YAYIN-KONTROL.command` checks the actual HTTPS preview after it exists. The local server PDF routes are **not public endpoints**.

## V18: Language integration
`ONIZLEME-BASLAT.command` builds the static preview: 97 distinct browser tools, 970 language-specific tool pages plus 10 directories and two policy pages. Language variants have localized titles, common UI, internal links, and noindex until editorial review. Guides and some diagnostics still use English/Turkish. Arabic has RTL layout. No new ad or analytics code.

`TAM-ONIZLEME.command` is a separate development-only mode: 125 distinct tools, 1,250 tool-language pages plus 12 directory/policy pages. Install the existing Python requirements and system conversion engines first (see OFFICE.md and previous setup). The 28 extra tools are not part of the static release. The server binds to localhost; HEIC may need an external library. Do not expose this server publicly. A domain/publish build with `full_local=True` is explicitly rejected. OCR languages remain English and Turkish; changing UI language does not add OCR language models.

Render continues to build the static preview only. `--publish` retains noindex for the new language variants until full translation review. Do not treat preview pages as an indexed, live or advertising-approved site.

## V19
Read V19.md. The static package has 97 tools, 10 locales and localized policy content. 16 priority guides have additional translations; the remaining detailed translations are incomplete. Do not remove locale noindex or enable advertising before review. `YAYIN-KONTROL.command` now asks whether the deployed HTTPS site is a blocked-index preview or an explicitly reviewed indexable release. The actual Render Blueprint remains preview-only; the public build still requires verified operator/contact/domain and a separate review of hosting headers. The six checker tests exercise offline fixtures, not a deployed site. Use the private repository setup script only on the owner's machine. No production credentials are bundled.

## V20
See V20.md, LICENSE-REVIEW.md and GROWTH-PLAN.md. New public build script and separate public template must not replace default preview until operator review. No active advertising/analytics, verified owner information or live domain bundled. Use `NOVA_CHROMIUM=/usr/bin/chromium` only when that executable exists; CI installs Playwright Chromium. OCR selectable models need the 10 relevant Tesseract language packs. Release logs are local test results, not commercial clearance.

## V21
See V21.md. Static preview now includes 98 browser tools; local HEIF requires installed libheif CLI. Full local video-to-WAV remains available. No deployment or new GitHub push.

V22: Run `python tests/v22_priority_browser.py` for CSV, MIME, stale-output and locale regression checks. See V22.md.

## V24 document studio (localhost only)
After installing `requirements.txt` and the system prerequisites, run `python release/full_preview.py`. Use the advanced panels on PDF to Word (including PowerPoint), PDF to Excel, Watermark, Compress, Reverse PDF and Office conversion. The visual organizer supports at most 30 pages. The new Office batch accepts at most five documents. Encrypted Office files remain unsupported. The public static output intentionally excludes these local-only tools. Never deploy `server.py` as a public web service.

## V26 document studio

See `V26.md` for actual supported operations and limitations. `sandbox/` is an experimental, unverified worker-only Docker design, not a public service or a deployment configuration. Do not publish the document worker without independent runtime isolation, license, dependency and security review. The static package excludes all V26 document worker features.


V27: `document_next.py` contains four experimental local-only actions. Do not publish the document worker. OCR redaction reconstructs text from masked images; Office edits are not redaction. Read V27.md for limitations. Docker image remains unverified.

V30 formula mode and edited slide previews remain localhost-only. The formula subset is not a full Excel implementation; unsupported workbooks are rejected, cached values are recalculated within the supported subset, and full recalculation is requested on open. Undo/redo is session-only. See V30.md.

V31 Word conversion uses local LibreOffice and font families installed on the host (Liberation, DejaVu, Carlito, Caladea). The positioned-text mode validates a local round-trip; unsupported geometry is rejected. Do not interpret output diagnostics as exact Word rendering or PDF/A compliance. The worker image is still experimental. See V31.md.

## V32
See V32.md for the development-only Word/PDF tools, batch conversions and PDF/A candidate. Do not publish the document server.

## Connected ChatGPT Sites staging (125 tools)

The connected build adds Office to PDF to the 124 browser tools and exposes the advanced conversion panels. Its Worker serves the frontend, proxies same-origin conversion requests, and keeps the backend token in a server-side binding. It serves all pages with noindex. The independent static release still uses `render-build.sh`.

1. On a Linux Docker host, build the dedicated worker image with `docker build -f sandbox/connected.Dockerfile -t nova-connected:staging .`. Verify the exact image and native dependencies with synthetic files before accepting any uploads. Use its immutable `sha256:` image ID.
2. Set `NOVA_CONVERSION_IMAGE` and a randomly generated URL-safe `NOVA_CONVERSION_TOKEN` in the gateway environment. Run `python3 sandbox/connected_gateway.py`. The gateway listens on port 8766 on loopback and requires the token for conversions. Terminate HTTPS at a reverse proxy on the same host, bound to the staging hostname. Set request size, timeout, rate limits, and access controls at the proxy. Run per-job isolation checks on the Docker host before connecting the Site.
3. For a registered Site, run `python3 -m release.sites_build --out dist --hosting-manifest .openai/hosting.json` from the source checkout. The manifest must be for a Worker Site. Set the HTTPS gateway origin in `NOVA_CONVERSION_ORIGIN` and the same token in the Site's server environment. Keep the Site private during staging and test with synthetic files. Only the Worker bundle is published to Sites. The conversion engines stay on the Docker host.

The generated bundle without a registered manifest is usable for local checks. It is not a deployment archive. Before hosting the engines, complete the applicable release and dependency licensing reviews in this file and `LICENSE-REVIEW.md`.
