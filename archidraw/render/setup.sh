#!/usr/bin/env bash
# Готовит рендер: движок draw.io + headless Chromium + шрифт Liberation Sans.
# Всё складывается в кэш вне репозитория (~300 МБ), в git ничего не попадает.
set -euo pipefail
CACHE="${ARCHIDRAW_CACHE:-$HOME/.cache/archidraw}"
mkdir -p "$CACHE/npm" "$CACHE/drawio"

cd "$CACHE/npm"
[ -f package.json ] || npm init -y >/dev/null
[ -d node_modules/pdf-lib ] || npm i --no-fund --no-audit puppeteer-core @sparticuz/chromium pdfjs-dist pdf-lib

cd "$CACHE/drawio"
if [ ! -f src/main/webapp/js/app.min.js ]; then
  git init -q .
  git remote add origin https://github.com/jgraph/drawio 2>/dev/null || true
  git sparse-checkout set --no-cone '/src/main/webapp/js/' '/src/main/webapp/shapes/' \
    '/src/main/webapp/styles/' '/src/main/webapp/export3.html' '/src/main/webapp/mxgraph/'
  git fetch -q --depth 1 --filter=blob:none origin dev
  git checkout -q FETCH_HEAD
fi
echo "рендер готов: $CACHE"
