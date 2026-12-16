#!/usr/bin/env python3
"""Assemble build/web: the page, the wasm engine, and the game data.

Game data is symlinked from the installed QCDE Flatpak (Freedoom and QCDE
pk3s), so nothing large is copied. manifest.json lists what the page should
download into the engine's virtual filesystem for each profile.
"""
import hashlib
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WASM = os.path.join(ROOT, "build", "wasm")
OUT = os.path.join(ROOT, "build", "web")
GAMES = "/var/lib/flatpak/app/net.qcde.QCDE/current/active/files/share/games"

ENGINE_FILES = ["q-zandronum.js", "q-zandronum.wasm"]
ENGINE_PK3S = ["q-zandronum.pk3", "skulltag_actors.pk3", "brightmaps.pk3"]
FREEDOOM = os.path.join(GAMES, "doom", "freedoom2.wad")
QCDE = [
    os.path.join(GAMES, "qcde", "wads", "QCDEv3.1_beta_3.pk3"),
    os.path.join(GAMES, "qcde", "wads", "QCDEmaps3.1_beta_3.pk3"),
    os.path.join(GAMES, "qcde", "wads", "QCDEmus3.0.pk3"),	# music
]

# WhoDunIt may be passed on only as it is and with its text file, so both are
# copied unchanged. Unpack whodunit.zip (idgames archive) into build/whodunit.
WHODUNIT = os.path.join(ROOT, "build", "whodunit")
WHODUNIT_SHA256 = "37fd115cd9745d69cab6b444321355fb3c47a05978d2d5bd0cbdc5569cb68d32"
WHODUNIT_MAPS = ["Asylum", "Now Museum, Now You Don't!", "Clock Town", "Confinement", "Men's Night Out", "Surrounded",
                 "Cradle Under The Star", "St. Mercy Hospital", "Applesauce Factory", "Slaughter Seminar", "Bunker Down",
                 "Where-house", "Echo Ridge"]

COMMON_ARGS = ["-iwad", "/data/freedoom2.wad", "-width", "1280", "-height", "720",
               "+fullscreen", "0", "+vid_renderer", "1", "+snd_backend", "openal"]


def link(src, name):
    dst = os.path.join(OUT, name)
    if os.path.lexists(dst):
        os.remove(dst)
    os.symlink(src, dst)


def entry(name, fspath):
    st = os.stat(os.path.join(OUT, name))
    # size + mtime form the cache key in the page, so a changed file is
    # downloaded again while unchanged files load from the browser cache.
    return {"url": name, "path": fspath, "size": st.st_size, "mtime": int(st.st_mtime)}


PIECE = 8 * 1024 * 1024   # must match peerfiles.js


def pieces(path):
    """SHA-256 of each 8 MB piece, so players can check files they get from
    the host of a match."""
    out = []
    with open(path, "rb") as f:
        while data := f.read(PIECE):
            out.append(hashlib.sha256(data).hexdigest())
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    # The multiplayer host's server (optional until it's built everywhere).
    server_dir = os.path.join(ROOT, "build", "wasm-server")
    for f in ("q-zandronum-server.js", "q-zandronum-server.wasm"):
        if os.path.exists(os.path.join(server_dir, f)):
            src = os.path.join(server_dir, f)
            dst = os.path.join(OUT, f)
            if os.path.lexists(dst): os.remove(dst)
            os.symlink(src, dst)
    for page in ("index.html", "nettest.html", "servertest.html", "qz-server-worker.js", "qznet.js", "peerfiles.js", "p2p.js"):
        shutil.copy(os.path.join(ROOT, "web", page), os.path.join(OUT, page))
    shutil.copytree(os.path.join(ROOT, "web", "vendor"), os.path.join(OUT, "vendor"), dirs_exist_ok=True)
    for f in ENGINE_FILES + ENGINE_PK3S:
        src = os.path.join(WASM, f)
        if not os.path.exists(src):
            sys.exit(f"missing {src}: run `pixi run -e wasm build-wasm` first")
        link(src, f)

    data = {}
    for path in [FREEDOOM] + QCDE:
        if not os.path.exists(path):
            sys.exit(f"missing game data {path}")
        name = "data-" + os.path.basename(path)
        link(path, name)
        data[path] = name

    # Freedoom's menu art for the page's Freedoom screen.
    import subprocess
    subprocess.run([sys.executable, os.path.join(ROOT, "web", "extract_freedoom_ui.py"), FREEDOOM,
                    os.path.join(OUT, "ui", "freedoom")], check=True)

    # Engine pk3s go next to the "executable" (the filesystem root), where
    # the engine looks for them; game data goes under /data.
    engine = [entry(f, "/" + f) for f in ENGINE_PK3S]
    freedoom = engine + [entry(data[FREEDOOM], "/data/freedoom2.wad")]
    # QCDE's own files are supplied by each player (downloaded from the QCDE
    # site and dropped onto the page); they're marked "user" so a public
    # build can leave them out. The local dev server still serves them.
    qcde = freedoom + [dict(entry(data[p], "/data/" + os.path.basename(p)), user=True, name=os.path.basename(p), pieces=pieces(p))
                       for p in QCDE]

    whodunit = None
    if os.path.exists(os.path.join(WHODUNIT, "whodunit.pk3")):
        with open(os.path.join(WHODUNIT, "whodunit.pk3"), "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != WHODUNIT_SHA256:
                sys.exit("build/whodunit/whodunit.pk3 isn't the released file")
        for f in ("whodunit.pk3", "whodunit.txt"):
            link(os.path.join(WHODUNIT, f), f)
        # Its own logo and console background, for its menu here
        os.makedirs(os.path.join(OUT, "ui", "whodunit"), exist_ok=True)
        with zipfile.ZipFile(os.path.join(WHODUNIT, "whodunit.pk3")) as z:
            for name, f in (("Graphics/WDIMAIN.png", "logo.png"), ("Graphics/CONBACK.png", "back.png")):
                with open(os.path.join(OUT, "ui", "whodunit", f), "wb") as fh:
                    fh.write(z.read(name))
        whodunit = freedoom + [entry("whodunit.pk3", "/data/whodunit.pk3")]

    # Build id: changes whenever the engine or a page script does. The page
    # appends it to their URLs so browsers and CDNs never serve stale ones.
    h = hashlib.sha1()
    for f in ENGINE_FILES + ["qznet.js", "qz-server-worker.js", "peerfiles.js", "p2p.js"]:
        with open(os.path.join(OUT, f), "rb") as fh:
            h.update(fh.read())
    manifest = {
        "build": h.hexdigest()[:12],
        "profiles": {
            "freedoom": {"label": "Freedoom", "files": freedoom, "args": COMMON_ARGS + ["-warp", "01"],
                         "host": {"maps": [f"MAP{i:02d}" for i in range(1, 33)], "fraglimit": 20, "timelimit": 10}},
            "qcde": {
                "label": "QCDE 3.1 beta 3",
                "files": qcde,
                "args": COMMON_ARGS + ["-file"] + ["/data/" + os.path.basename(p) for p in QCDE],
                # Hosting defaults follow QCDE's own server setup (its
                # Doomseeker tmpserver.ini): deathmatch, 50 frags, 10 min.
                "host": {
                    "maps": [f"QCDE{i:02d}" for i in range(1, 51)] + ["QCDF01", "QCDF02"] + [f"QCDL{i:02d}" for i in range(1, 14)],
                    "fraglimit": 20, "timelimit": 10, "bots": 2,
                    "args": ["+sv_showItemTimers", "true", "+sv_railjump", "false", "+sv_showStackLeft", "true"],
                },
                "userFiles": {
                    "downloads": [
                        {"url": "https://qzandronum.com/builds/download/qcde/Linux%20amd64/",
                         "label": "qzandronum.com (1.1 GB .tar.gz)"},
                        {"url": "https://www.moddb.com/mods/quake-champions-doom-edition/downloads/qcde-v31-beta-mod-files-only",
                         "label": "ModDB (975 MB .zip)"},
                    ],
                },
            },
        }
    }
    if whodunit:
        manifest["profiles"]["whodunit"] = {
            "label": "WhoDunIt",
            "files": whodunit,
            "args": COMMON_ARGS + ["-file", "/data/whodunit.pk3"],
            "single": ["+survival", "1", "+map", "WDI07"],
            "host": {"kind": "whodunit", "maps": [f"WDI{i:02d}" for i in range(1, 14)], "names": WHODUNIT_MAPS},
        }
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"staged {OUT}")


if __name__ == "__main__":
    main()
