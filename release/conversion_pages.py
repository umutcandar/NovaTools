"""Browser conversions using isolated, same-origin workers."""

try:
    from .pdf_pages import file_page
except ImportError:
    from pdf_pages import file_page


OCR_LANGUAGES = {
    "tur+eng": "Türkçe + English", "eng": "English", "tur": "Türkçe",
    "deu": "Deutsch", "fra": "Français", "spa": "Español", "por": "Português",
    "ita": "Italiano", "ara": "العربية", "rus": "Русский", "hin": "हिन्दी",
}
MEDIA_FORMATS = {
    "flac": ("FLAC converter", "FLAC dönüştürücü"),
    "mp3": ("MP3 converter", "MP3 dönüştürücü"),
    "mp4": ("MP4 converter", "MP4 dönüştürücü"),
    "ogg": ("OGG audio converter", "OGG ses dönüştürücü"),
    "webm": ("WebM converter", "WebM dönüştürücü"),
}
MEDIA_ACCEPT = "video/*,audio/*,.mkv,.m4a,.aac,.m4v,.ts,.oga,.opus"
CONVERSION_TOOLS = {
    "heic": ("HEIC to JPG", "HEIC → JPG", "image"),
    "ocr": ("Image to text (OCR)", "Görselden metin (OCR)", "utility"),
    "pdf-encrypt": ("Protect PDF with password", "PDF’ye parola ekle", "utility"),
    "pdf-unlock": ("Unlock PDF with known password", "Bilinen parolayla PDF aç", "utility"),
    "batch-convert": ("Batch media converter", "Toplu ses ve video dönüştürme", "utility"),
    **{f"convert-{fmt}": (*titles, "utility") for fmt, titles in MEDIA_FORMATS.items()},
}


def conversion_page(action):
    title = CONVERSION_TOOLS[action][0]
    if action == "heic":
        return file_page(action, title, ".heic,.heif,image/heic,image/heif",
                         "", "Download JPG", "heic")
    if action == "ocr":
        options = "".join(f'<option value="{code}">{name}</option>' for code, name in OCR_LANGUAGES.items())
        setting = ('<label for="pdf-setting">Recognition language</label>'
                   f'<select id="pdf-setting">{options}</select>')
        return file_page(action, title, ".png,.jpg,.jpeg,.tiff,.tif,.bmp",
                         setting, "Download text", "ocr")
    if action in {"pdf-encrypt", "pdf-unlock"}:
        encrypt = action == "pdf-encrypt"
        autocomplete = "new-password" if encrypt else "off"
        label = "Password" if encrypt else "Known password"
        setting = (f'<label for="pdf-setting">{label}</label>'
                   f'<input id="pdf-setting" type="password" maxlength="127" autocomplete="{autocomplete}" required>')
        return file_page(action, title, "application/pdf,.pdf", setting, "Download PDF", "password")
    if action == "batch-convert":
        options = "".join(f'<option value="{kind}">{kind.upper()}</option>' for kind in ("wav", *MEDIA_FORMATS))
        setting = ('<label for="pdf-setting">Output format</label>'
                   f'<select id="pdf-setting">{options}</select>')
        scripts = '<script src="local-files.js" defer></script>'
        return file_page(action, title, MEDIA_ACCEPT, setting, "Download ZIP", "batch",
                         extra_script=scripts, multiple=True)
    return file_page(action, title, MEDIA_ACCEPT, "", "Download", "media")
