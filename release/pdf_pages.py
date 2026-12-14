"""Generate the browser-only PDF tools from the shared catalog."""

from html import escape


PDF_PAGE_TOOLS = {
    "merge": ("Merge PDF", "PDF birleştir", "utility"),
    "split": ("Extract PDF pages", "PDF sayfa ayır", "utility"),
    "rotate": ("Rotate PDF", "PDF döndür", "utility"),
    "delete": ("Delete PDF pages", "PDF sayfa sil", "utility"),
    "reverse": ("Reverse PDF pages", "PDF sayfa sırasını ters çevir", "utility"),
    "pdf-number": ("Add PDF page numbers", "PDF sayfa numarası ekle", "utility"),
    "pdf-metadata": ("Clear PDF document metadata", "PDF belge üst verilerini temizle", "utility"),
    "pdf-watermark": ("Add PDF watermark", "PDF filigranı ekle", "utility"),
}

PDF_READ_TOOLS = {
    "pdf-word": ("PDF to Word", "PDF → Word", "utility"),
    "pdftext": ("PDF to text", "PDF → metin", "utility"),
    "pdf-text-server": ("PDF to text by page", "PDF → sayfa sayfa metin", "utility"),
    "pdfjpg": ("PDF to JPG", "PDF → JPG", "utility"),
    "pdfpng": ("PDF to PNG", "PDF → PNG", "utility"),
    "pdfcompress": ("Compress PDF (rasterized)", "PDF sıkıştır (görsel tabanlı)", "utility"),
    "pdf-images": ("Extract PDF images", "PDF görsellerini çıkar", "utility"),
    "pdf-excel": ("PDF to Excel", "PDF → Excel", "utility"),
}

PDF_TOOLS = {**PDF_PAGE_TOOLS, **PDF_READ_TOOLS}


def pdf_page(action):
    title, _, _ = PDF_TOOLS[action]
    page_number = ('<label for="pdf-setting">Page number</label>'
                   '<input id="pdf-setting" type="number" min="1" max="150" value="1" required>')
    setting = {
        "split": page_number,
        "pdfjpg": page_number,
        "pdfpng": page_number,
        "rotate": '<label for="pdf-setting">Rotation angle</label>'
                  '<select id="pdf-setting"><option value="90">90°</option>'
                  '<option value="180">180°</option><option value="270">270°</option></select>',
        "delete": '<label for="pdf-setting">Pages to remove</label>'
                  '<input id="pdf-setting" type="text" placeholder="2,4-6" maxlength="1000" required>',
        "pdfcompress": '<label for="pdf-setting">Quality (%)</label>'
                       '<input id="pdf-setting" type="number" min="10" max="90" value="60" required>',
        "pdf-watermark": '<label for="pdf-setting">Watermark text</label>'
                         '<input id="pdf-setting" type="text" dir="auto" maxlength="80" required>',
    }.get(action, "")
    download = {
        "pdf-word": "Download Word",
        "pdftext": "Download text",
        "pdf-text-server": "Download text",
        "pdfjpg": "Download JPG",
        "pdfpng": "Download PNG",
        "pdf-images": "Download ZIP",
        "pdf-excel": "Download Excel",
    }.get(action, "Download PDF")
    notice = ('<p>Word output contains editable text and page breaks.</p>'
              if action == "pdf-word" else "")
    extra_script = {
        "pdf-word": '<script src="local-files.js" defer></script>',
        "pdf-images": '<script src="local-files.js" defer></script>',
        "pdf-excel": '<script src="local-files.js" defer></script>',
        "pdfcompress": '<script src="pdf-lib.min.js" defer></script>',
    }.get(action, "")
    return file_page(action, title, "application/pdf,.pdf", setting, download,
                     "reader" if action in PDF_READ_TOOLS else "pdf", notice,
                     extra_script, multiple=action == "merge")


def file_page(action, title, accept, setting, download, engine, notice="", extra_script="", *, multiple=False):
    multiple_attr = " multiple" if multiple else ""
    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="noindex,nofollow">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="description" content="{escape(title)} in your browser.">
  <title>{escape(title)} | NovaTools</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header><b><a href="index.html">NovaTools</a></b><a href="index.html">All tools</a></header>
  <main class="tool-shell">
    <section class="tool-panel">
      <h1>{escape(title)}</h1>
      <p>Processed in your browser; no upload.</p>
      {notice}
      <form id="pdf-form" data-action="{action}" data-engine="{engine}">
        <label class="dropzone" id="pdf-drop" for="pdf-file">Choose or drop files
          <input id="pdf-file" type="file" accept="{escape(accept)}"{multiple_attr}>
        </label>
        <p class="selected" id="pdf-files" dir="auto"></p>
        {setting}
        <button id="pdf-run" type="submit" disabled>Process</button>
      </form>
      <p id="pdf-status" role="status" aria-live="polite"></p>
      <a id="pdf-download" class="download-btn" hidden>{download}</a>
    </section>
  </main>
  <footer><a href="privacy.html">Privacy</a> · <a href="THIRD-PARTY.txt">Licenses / Lisanslar</a></footer>
  {extra_script}
  <script src="pdf-tools.js" defer></script>
  <script src="v12-theme.js" defer></script>
</body>
</html>"""
    return "\n".join(line.rstrip() for line in page.splitlines()) + "\n"
