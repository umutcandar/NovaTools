#!/bin/bash
# Import into the existing NovaTools repository, with a normal fast-forward push.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
REPO=umutcandar/NovaTools
command -v git >/dev/null || { echo 'Git gerekli.'; exit 1; }
command -v python3 >/dev/null || { echo 'Python 3 gerekli.'; exit 1; }
command -v gh >/dev/null || { echo 'GitHub CLI gerekli: https://cli.github.com/'; exit 1; }
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --web --git-protocol https
fi
[[ "$(gh api user --jq .login)" == "umutcandar" ]] || { echo 'umutcandar hesabıyla giriş yapın.'; exit 1; }
[[ "$(gh repo view "$REPO" --json nameWithOwner --jq .nameWithOwner)" == "$REPO" ]] || { echo 'Hedef depo doğrulanamadı.'; exit 1; }
echo "Hedef: $REPO (mevcut görünürlük: $(gh repo view "$REPO" --json visibility --jq .visibility))"
echo 'Mevcut uzak dosyalar silinmeyecek. Sadece paket içindeki kaynaklar güncellenecek.'
gh auth setup-git
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
git clone --branch main --single-branch "https://github.com/$REPO.git" "$TMP/repo"
python3 - "$ROOT" "$TMP/repo" <<'PY'
import hashlib,json,sys,shutil
from pathlib import Path
src,dst=map(Path,sys.argv[1:]); manifest=json.loads((src/'SOURCE-MANIFEST.json').read_text())
for item in manifest['files']:
    rel=Path(item['path']); a=src/rel; b=dst/rel
    if rel.is_absolute() or '..' in rel.parts or '.git' in rel.parts or a.is_symlink() or not a.is_file(): raise SystemExit(f'Unsafe source: {rel}')
    if hashlib.sha256(a.read_bytes()).hexdigest()!=item['sha256']: raise SystemExit(f'Source hash mismatch: {rel}')
    if dst.resolve() not in b.resolve().parents or b.is_symlink(): raise SystemExit(f'Unsafe destination: {rel}')
    b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(a,b)
shutil.copy2(src/'SOURCE-MANIFEST.json',dst/'SOURCE-MANIFEST.json')
print(f"Verified and copied {len(manifest['files'])} files")
PY
cd "$TMP/repo"
git add -A
if git diff --cached --quiet; then echo 'Depo zaten güncel.'; exit 0; fi
git diff --cached --stat
if [[ "${1:-}" == '--dry-run' ]]; then echo 'Dry run: hiçbir değişiklik gönderilmedi.'; exit 0; fi
git -c user.name=umutcandar -c user.email="$(gh api user --jq .id)+umutcandar@users.noreply.github.com" commit -m 'Import NovaTools V32 source and tests'
git push origin HEAD:main
LOCAL=$(git rev-parse HEAD); REMOTE=$(git ls-remote origin refs/heads/main | cut -f1)
[[ "$LOCAL" == "$REMOTE" ]] || { echo 'Uzak commit doğrulaması başarısız.'; exit 1; }
echo "Doğrulandı: https://github.com/$REPO/commit/$LOCAL"
