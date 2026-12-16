# Hosting the browser build

`pixi run -e wasm build-wasm` builds the engine; `pixi run -e wasm stage-web`
assembles everything the page needs in `build/web/`:

| File | What it is |
|---|---|
| `index.html` | The page (loader, profiles, mouse capture, resize, audio unlock) |
| `q-zandronum.js`, `q-zandronum.wasm` | The engine |
| `manifest.json` | Build id + profiles (which game files to load, engine args) |
| `*.pk3`, `data-*.wad/pk3` | Engine resources and game data (symlinks in dev) |

`pixi run -e wasm serve-web` serves it on <http://localhost:8080/> for
development (`web/serve.py`: no caching, correct MIME types).

## Production checklist

**HTTPS.** Required for the OPFS game-data cache, pointer lock and
fullscreen everywhere except `localhost`.

**MIME types.** `.wasm` must be `application/wasm` so browsers can compile
it while it downloads. `.js` as `text/javascript`.

**Compression.** Serve `q-zandronum.wasm`, `q-zandronum.js` and
`index.html` with Brotli (or gzip): the wasm shrinks to roughly a third.
Don't bother compressing `.pk3` files; they are zip archives already.

**Caching.** The page loads the engine as `q-zandronum.js?v=<build>` /
`q-zandronum.wasm?v=<build>`, with `<build>` from `manifest.json`, so:

- `index.html`, `manifest.json`: `Cache-Control: no-cache` (always revalidate)
- `q-zandronum.js`, `q-zandronum.wasm`: `Cache-Control: public, max-age=31536000, immutable`
- game data (`.pk3`, `.wad`): long max-age is fine; the page caches them in
  OPFS itself and only re-downloads when size/mtime in the manifest change.

**No cross-origin isolation needed.** The build doesn't use threads, so no
COOP/COEP headers (those would only be required for `SharedArrayBuffer`).

**Game data licensing.** Freedoom is freely redistributable. QCDE's assets
are derived from commercial games; only host them where you're allowed to.

**Files from the host.** Files marked `user` in the manifest (QCDE's) aren't on
the site. A player who opens an invite link without them gets them from the
host's browser over a second WebRTC data channel (`peerfiles.js`), and checks
each 8 MB piece against the SHA-256 in the manifest. A cut-off transfer keeps
the files that finished.

### Example: Caddy

```caddy
qz-web.example.com {
	root * /srv/qz-web
	encode zstd gzip
	@engine path /q-zandronum.js /q-zandronum.wasm
	header @engine Cache-Control "public, max-age=31536000, immutable"
	@page path / /index.html /manifest.json
	header @page Cache-Control "no-cache"
	file_server
}
```

### Example: nginx

```nginx
types { application/wasm wasm; }
gzip on;
gzip_types application/wasm text/javascript application/javascript text/html application/json;
location = /index.html    { add_header Cache-Control "no-cache"; }
location = /manifest.json { add_header Cache-Control "no-cache"; }
location ~ ^/q-zandronum\.(js|wasm)$ { add_header Cache-Control "public, max-age=31536000, immutable"; }
```

When copying `build/web` to a server, dereference the symlinks
(`cp -rL build/web /srv/qz-web` or `rsync -L`).

## Page behaviour

- **Resolution** follows the window (device pixels, capped at ~2560×1440
  worth of pixels), at whichever shape the engine draws undistorted (4:3 to
  21:9) fills most of it, with black bars on one axis. It changes live with
  `vid_setmode` on resize or fullscreen.
- **Mouse**: the engine only reads the mouse while it is captured (pointer
  lock). Click the game to capture; Esc releases it (a browser rule). In
  menus and the console the game draws its own cursor while captured.
- **Fullscreen** button: in Chromium browsers it also uses the Keyboard Lock
  API so Esc reaches the game (hold Esc to leave fullscreen).
- **Audio** starts on the first click/key press (browser autoplay rules).

## URL options

`profile=qcde` (or `freedoom`, `whodunit`) start without the menu ·
`resetsettings` forget that game's saved settings · `map=QCDE05` start on a map ·
`stats` fps/draw stats in the console · `log` engine output on screen ·
`extra=...` extra engine arguments · `env=NAME=VALUE,...` environment
variables (e.g. `QZ_FPS=1000` for a timer-driven loop, `GLES_STREAM=ring`) ·
`autoshot=N` screenshot at game tic N · `nocache` / `clearcache`.
