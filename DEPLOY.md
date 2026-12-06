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
