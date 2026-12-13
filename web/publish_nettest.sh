#!/usr/bin/env bash
# Publish the WebRTC connection test page to GitHub Pages.
# The site repo holds only nettest.html (served as index.html) and web/vendor,
# so nothing else from this project becomes public.
set -euo pipefail
REPO="${NETTEST_REPO:-DaveLearn/qcde-nettest}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SITE="$ROOT/build/nettest-site"

if [ ! -d "$SITE/.git" ]; then
  rm -rf "$SITE"
  gh repo clone "$REPO" "$SITE" 2>/dev/null || { mkdir -p "$SITE"; git -C "$SITE" init -q -b main; git -C "$SITE" remote add origin "https://github.com/$REPO.git"; }
fi
rm -rf "$SITE/vendor"
cp "$ROOT/web/nettest.html" "$SITE/index.html"
cp -r "$ROOT/web/vendor" "$SITE/vendor"
touch "$SITE/.nojekyll"
cat > "$SITE/README.md" <<'MD'
# QCDE connection test

Checks that two browsers can connect peer-to-peer over WebRTC, as groundwork for
browser multiplayer in a web port of Quake Champions: Doom Edition.

Open the page, click **Host a test room**, and share the link. Connection details
pass through public Nostr relays or BitTorrent trackers (via the vendored
[Trystero](https://github.com/dmotz/trystero), MIT), encrypted with the room code.
MD
cd "$SITE"
git add -A
if git diff --cached --quiet; then echo "nettest site unchanged"; exit 0; fi
git commit -q -m "Update connection test from $(git -C "$ROOT" rev-parse --short HEAD)"
git push -q -u origin main
echo "pushed to https://github.com/$REPO"
