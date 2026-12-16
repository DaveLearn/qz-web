#!/usr/bin/env python3
"""Assemble a public build of the browser game for GitHub Pages.

Writes build/site (the gh-pages checkout that publish_site.sh pushes): the
game page, the connection test page (nettest.html), multiplayer scripts,
both engines (client and server), the engine pk3s, freedoom2.wad, a
manifest with the Freedoom and QCDE profiles (QCDE's own files are not
included: players supply them), and the licences, including where to get
the engine source (the Zandronum licence requires that for binary
distributions).

Run `pixi run -e wasm stage-web` first so build/web is current.
"""
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "build", "web")
OUT = os.path.join(ROOT, "build", "site")
SOURCE_URL = os.environ.get("ENGINE_SOURCE_URL", "https://github.com/DaveLearn/Q-Zandronum/tree/gles3-web")
ENGINE = os.path.join(ROOT, "engine")

PAGE_FILES = ["index.html", "nettest.html", "qznet.js", "peerfiles.js", "p2p.js", "qz-server-worker.js",
              "q-zandronum.js", "q-zandronum.wasm",
              "q-zandronum-server.js", "q-zandronum-server.wasm"]


def main():
    manifest = json.load(open(os.path.join(WEB, "manifest.json")))
    profile = manifest["profiles"]["freedoom"]
    # QCDE is offered too, but its own files (marked "user") aren't
    # published: each player downloads QCDE and drops it onto the page.
    qcde = manifest["profiles"].get("qcde")
    # Start clean, but keep the checkout's .git.
    os.makedirs(OUT, exist_ok=True)
    for name in os.listdir(OUT):
        path = os.path.join(OUT, name)
        if name != ".git":
            shutil.rmtree(path) if os.path.isdir(path) and not os.path.islink(path) else os.remove(path)

    for f in PAGE_FILES:
        src = os.path.join(WEB, f)
        if not os.path.exists(src):
            sys.exit(f"missing {src}: build both engines and run stage-web first")
        shutil.copyfile(src, os.path.join(OUT, f))   # follows symlinks
    shutil.copytree(os.path.join(WEB, "vendor"), os.path.join(OUT, "vendor"))
    shutil.copytree(os.path.join(WEB, "ui"), os.path.join(OUT, "ui"))
    whodunit = manifest["profiles"].get("whodunit")
    if whodunit:
        shutil.copyfile(os.path.join(WEB, "whodunit.txt"), os.path.join(OUT, "whodunit.txt"))   # its licence: always together
    for f in profile["files"] + (qcde["files"] if qcde else []) + (whodunit["files"] if whodunit else []):
        if not f.get("user") and not os.path.exists(os.path.join(OUT, f["url"])):
            shutil.copyfile(os.path.join(WEB, f["url"]), os.path.join(OUT, f["url"]))

    profiles = {"freedoom": profile}
    if qcde:
        profiles["qcde"] = qcde
    if whodunit:
        profiles["whodunit"] = whodunit
    json.dump({"build": manifest["build"], "profiles": profiles},
              open(os.path.join(OUT, "manifest.json"), "w"), indent=1)

    lic = os.path.join(OUT, "licenses")
    os.makedirs(lic)
    shutil.copyfile(os.path.join(ENGINE, "LICENSE.txt"), os.path.join(lic, "Zandronum-LICENSE.txt"))
    shutil.copyfile(os.path.join(ENGINE, "docs", "BUILDLIC.TXT"), os.path.join(lic, "BUILDLIC.TXT"))
    shutil.copyfile(os.path.join(ROOT, "licenses", "Freedoom-COPYING.txt"), os.path.join(lic, "Freedoom-COPYING.txt"))
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    with open(os.path.join(OUT, "SOURCE.md"), "w") as fh:
        fh.write(f"""# Source code

This is a browser build (WebAssembly) of Q-Zandronum, a fork of Zandronum,
running Freedoom.

- Page, multiplayer and build scripts: https://github.com/DaveLearn/qz-web
- Engine source, including the browser port: {SOURCE_URL}
- Upstream engine: https://github.com/IgeNiaI/Q-Zandronum
- Freedoom: https://freedoom.github.io/ (licence in licenses/Freedoom-COPYING.txt)
- WhoDunIt, by Conflagrated, Theshooter7, TheMisterCat, Peanut, Zeberpal and
  others: whodunit.pk3, unmodified, with its text file whodunit.txt
- Trystero (WebRTC signalling): https://github.com/dmotz/trystero (licence in vendor/)

Engine licences: licenses/Zandronum-LICENSE.txt, licenses/BUILDLIC.TXT, and
the notices in each source file.
""")
    total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(OUT) if ".git" not in dp.split(os.sep) for f in fs)
    print(f"assembled {OUT}: {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
