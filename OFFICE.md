# Local Office / Word conversion

Run the local server using the existing launch command; use `convert-office.html` for Word-to-PDF or `pdf-word.html` for PDF-to-Word. Advanced tools are localhost-only. The original CLI (`python office_engine.py input.docx output.pdf`) now shares the screened Office export engine. DOCX/ODT defaults to print quality; other Office formats use balanced export.

See V31.md for conversion modes, font requirements, output diagnostics and limitations. No claims of exact Microsoft Word parity, PDF/A conformance or production isolation. Do not expose the local server publicly.
