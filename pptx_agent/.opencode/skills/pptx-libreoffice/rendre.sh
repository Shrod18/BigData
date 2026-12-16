#!/usr/bin/env bash
# Rend deck.pptx (dossier courant) en images : captures/agent/slide-N.png
set -euo pipefail
rm -rf captures/agent && mkdir -p captures/agent
soffice -env:UserInstallation=file:///tmp/lo_profil_agent --headless \
    --convert-to pdf --outdir captures/agent deck.pptx >/dev/null 2>&1
pdftoppm -png -scale-to-x 1280 -scale-to-y -1 captures/agent/deck.pdf captures/agent/slide
ls captures/agent/*.png
