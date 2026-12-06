#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
fail(){ printf '\n%s\n' "$1" >&2; exit 1; }
command -v git >/dev/null || fail 'Git gerekli.'
command -v python3 >/dev/null || fail 'Python 3 gerekli.'
if ! command -v gh >/dev/null; then
  command -v brew >/dev/null || fail 'GitHub CLI gerekli: https://cli.github.com/'
  brew install gh
fi
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --web --git-protocol https
fi
OWNER="$(gh api user --jq .login)"
[[ -n "$OWNER" ]] || fail 'GitHub hesabı doğrulanamadı.'
REPO="${OWNER}/novatools"
if gh repo view "$REPO" >/dev/null 2>&1; then
  fail "$REPO zaten var; var olan depoya dokunulmadı."
fi
[[ ! -e .git ]] || fail 'Bu klasör zaten Git deposu; güvenlik nedeniyle durduruldu.'
printf 'Hedef: %s (private). Mevcut depolar değişmeyecek.\n' "$REPO"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 release/build.py --out "$TMP/preview"
python3 release/preflight.py "$TMP/preview"
if command -v node >/dev/null; then node --test tests/*.cjs; else printf 'Node yok; JS testleri GitHub Actions üzerinde çalışacak.\n'; fi
git init -b main
git add -- '*.html' '*.js' '*.css' '*.py' '*.txt' '*.md' '*.json' '*.command' render-build.sh render-public-build.sh render.yaml render-public.template.yaml release tests .github .gitignore
git -c user.name="$OWNER" -c user.email="$(gh api user --jq .id)+${OWNER}@users.noreply.github.com" commit -m 'Initialize NovaTools V20'
gh auth setup-git
gh repo create "$REPO" --private --source="$ROOT" --remote=origin --push
printf '\nGitHub deposu: https://github.com/%s\n' "$REPO"
printf 'Kod gönderildi. Actions test sonucunu ve yayın ayarlarını kontrol edin.\n'

printf 'Render: https://dashboard.render.com/blueprints/new — yeni depoyu seç, değişiklikleri incele.\n'
