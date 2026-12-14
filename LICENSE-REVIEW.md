# Preliminary dependency and licensing review (V20)

The browser-only output contains original project HTML/CSS/JS and vendored QR and PDF libraries with third-party notices. Do not strip release/THIRD-PARTY.txt or publish the repository root. This is a component inventory and release boundary, not legal advice or a complete supply-chain/security audit.

| Component | Local version / license information | Decision |
|---|---|---|
| QR encoder | qrcode-terminal 0.12.0 vendored QRCode; MIT notice; upstream package Apache-2.0 notice included | Retain notices in static output; final provenance review needed |
| PDF page tools | pdf-lib 1.17.1 (MIT) and bundled dependency notices in release/THIRD-PARTY.txt | Serve the pinned bundle on the site origin and retain its notices |
| PDF text and rendering | Mozilla PDF.js 6.5.438 (Apache-2.0), with its main module and worker vendored | Serve both pinned files locally and retain the license and hashes |
| PyMuPDF | 1.26.7; AGPL-3.0 or commercial license, per installed metadata and upstream docs | Local development only; review AGPL obligations or commercial license before commercial deployment |
| pypdf | 5.9.0; BSD-3-Clause | Local only, review redistribution notices |
| Pillow | 12.3.0; MIT-CMU | Local only |
| python-docx | 1.2.0; MIT | Local only |
| openpyxl | 3.1.5; MIT | Local only |
| FFmpeg | Build-dependent LGPL/GPL; libx264 used by local converter | Local only; review actual build flags, codec patent and distribution implications |
| LibreOffice, Poppler, Tesseract | System tools with their own terms; OCR trained models separately distributed | Local only; check exact installed versions, model licensing, notices and redistribution |
| Playwright, OpenCV, python-pptx, ReportLab | QA tools only | Not in public static output |
| HEIC decoding | libheif-js 1.23.5 (LGPL-3.0) and bundled decoder libraries | Same-origin worker, with license text and rebuild sources in release/THIRD-PARTY.txt |
| PDF encryption | QPDF 12.4.3 (Apache-2.0) compiled by WASM Zoo 0.1.2 | Same-origin worker, with upstream and bundled notices |
| Browser OCR | Tesseract.js and core 7.0.0 with pinned integer LSTM models (Apache-2.0) | Serve the worker and selected language files locally and retain notices |
| Media processing | Mediabunny 1.66.5 (MPL-2.0), with LAME and FLAC encoder extensions | Serve the separate, replaceable worker scripts and notices. Video codecs are supplied by the browser. |

Versions above are installed development versions, not claims of latest or vulnerability-free software. The static package includes browser runtimes and OCR models. Public static package does not contain Python conversion engines. A full license/third-party rights and vulnerability review remains a release condition, especially for commercial backend service.

References:
- https://pymupdf.readthedocs.io/en/2.0/about.html
- https://ffmpeg.org/doxygen/7.0/md_LICENSE.html
- Existing release/THIRD-PARTY.txt and local Python package metadata.

V21: libheif CLI and underlying HEVC/AV1 decoders are external installed components, not vendored. Verify the exact version, applicable distribution and patent/codec license obligations before any public server rollout. Browser WAV uses native Web Audio and original PCM serialization.

V24: python-pptx 1.0.2 (installed metadata: MIT) is now a local conversion runtime dependency, not only a QA dependency. Retain applicable notices; verify transitive dependencies and distribution obligations before commercial deployment. New PDF/image features use the existing PyMuPDF/Pillow components; AGPL/commercial decision remains unresolved. No password-decryption dependency was included. No system-level sandbox test succeeded, and no public backend is approved.
