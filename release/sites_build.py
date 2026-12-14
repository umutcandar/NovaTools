"""Build a 125-tool, noindex Sites Worker preview with an opt-in conversion gateway."""

import argparse
import json
from pathlib import Path
import re
import tempfile

from .build import ROOT, build
from .localize import LANGS, read_table
from .preflight import audit


LOCAL_NOTICE = "Local development only. Not a public service."
CONNECTED_NOTICE = "Connected preview. Server tools upload the selected file to the conversion service."
LOCAL_GUARD = " if(!['localhost','127.0.0.1'].includes(location.hostname))throw Error(t('Requires local development server.','Yerel geliştirme sunucusu gerekli.'));\n"


def connected_assets(root):
    tools = build(root, full_local=True)
    notices = {"en": CONNECTED_NOTICE, **read_table("ui.tsv", LANGS[1:])[CONNECTED_NOTICE]}
    local_notices = {"en": LOCAL_NOTICE, **read_table("ui.tsv", LANGS[1:])[LOCAL_NOTICE]}
    local_ids = {tool["id"] for tool in tools if tool.get("local_only")}
    for page in root.glob("*.html"):
        source = page.read_text()
        lang = re.search(r'<html lang="([a-z]+)"', source)[1]
        source = source.replace(local_notices[lang], notices[lang]).replace(LOCAL_NOTICE, notices[lang])
        if page.name in ("privacy.html", "about.html"):
            source = re.sub(
                r'(<section data-policy-lang="([a-z]+)"[^>]*>)(<h1>[^<]+</h1>).*?(</section>)',
                lambda match: match[1] + match[3] + "<p>" + notices[match[2]] + "</p>" + match[4],
                source,
                flags=re.S,
            )
        if page.name.split(".")[0] in local_ids:
            # Put the disclosure above the first form, including the legacy image and PDF forms.
            source = re.sub(r'<main\b[^>]*>', lambda match: match[0] + f'<p class="locale-note">{notices[lang]}</p>',
                            source, count=1)
            source = source.replace(f'<p class="locale-note">{notices[lang]}</p></main>', '</main>', 1)
        page.write_text(source)
    app = root / "app.js"
    app_source = app.read_text()
    if app_source.count(LOCAL_GUARD) != 1:
        raise ValueError("Expected the full preview's hostname validation")
    app.write_text(app_source.replace(LOCAL_GUARD, "")
                   .replace("Processing locally…", "Processing on the conversion service…")
                   .replace("Yerel sunucuda işleniyor…", "Dönüştürme hizmetinde işleniyor…"))
    studio = root / "document-studio-ui.js"
    studio.write_text(studio.read_text().replace(LOCAL_NOTICE, CONNECTED_NOTICE)
                      .replace(local_notices["tr"], notices["tr"]))
    headers = root / "_headers"
    headers.write_text(headers.read_text().replace("connect-src 'none'", "connect-src 'self'"))
    report = audit(root, connected=True)
    if len(tools) != 125:
        raise ValueError(f"Expected 125 tools, found {len(tools)}")
    if not report["ok"]:
        raise ValueError("\n".join(report["errors"]))
    return report


def build_worker(out, hosting_manifest=None):
    out = Path(out).resolve()
    if out == ROOT or (ROOT in out.parents and out.name != "dist"):
        raise ValueError("Choose a dist output directory")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Worker output directory must be empty")
    if hosting_manifest is not None:
        hosting = json.loads(Path(hosting_manifest).read_text())
        if not isinstance(hosting.get("project_id"), str) or not hosting["project_id"] or "static" in hosting:
            raise ValueError("Use the registered Site's Worker hosting manifest")
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch) / "site"
        report = connected_assets(root)
        headers = dict(line.strip().split(": ", 1) for line in (root / "_headers").read_text().splitlines()[1:])
        assets = {p.name: p.read_text() for p in sorted(root.iterdir()) if p.is_file() and p.name != "_headers"}
        server = out / "server"
        server.mkdir(parents=True)
        # Use the documented Worker ESM shape and a single deployment entrypoint.
        router = Path(__file__).with_name("sites_worker.mjs").read_text()
        (server / "index.js").write_text(
            f"const assets={json.dumps(assets, ensure_ascii=False, separators=(',', ':'))};\n"
            f"const siteHeaders={json.dumps(headers)};\n" + router
        )
        if hosting_manifest is not None:
            manifest = out / ".openai" / "hosting.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps(hosting, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--hosting-manifest", type=Path)
    args = parser.parse_args()
    report = build_worker(args.out, args.hosting_manifest)
    print(f"Verified {report['html_pages']} noindex HTML pages and {report['files']} assets.")
