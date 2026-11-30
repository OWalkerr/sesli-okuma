#!/usr/bin/env bash
# web/sesli-okuma.html -> docs/index.html (GitHub Pages için tam HTML belgesi)
set -e
cd "$(dirname "$0")/.."
{
  printf '<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
  printf '<meta name="theme-color" content="#0d6b6b"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">'
  printf '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%%}[hidden]{display:none!important}</style></head><body>\n'
  cat web/sesli-okuma.html
  printf '\n</body></html>\n'
} > docs/index.html
touch docs/.nojekyll
echo "docs/index.html güncellendi"
