# qz-web

Q-Zandronum, the multiplayer Doom engine, in a browser tab. Pick a game, then
play alone or host a match and send your friends one link. Players connect
directly to each other over WebRTC, so there's no game server to run.

**Play:** <https://davelearn.github.io/qz-web/>

| Game | Game files |
|---|---|
| [Freedoom](https://freedoom.github.io/) | Included |
| WhoDunIt, a murder mystery by Conflagrated, Theshooter7, TheMisterCat and others | Included |
| Quake Champions: Doom Edition 3.1 beta 3 | The host adds their own copy (the page links to the download); players who join get it from the host |

This is one of the games in [Netfest](https://github.com/DaveLearn/netfest). It
runs on [our fork](https://github.com/DaveLearn/Q-Zandronum/tree/gles3-web)
of [Q-Zandronum](https://github.com/IgeNiaI/Q-Zandronum), with a GLES3 renderer
and a WebAssembly port.

## Layout

| Path | What it is |
|---|---|
| `engine` | The engine, as a git submodule |
| `web/` | The page, multiplayer code, and the scripts that stage and publish the site |
| `pixi.toml` | Tools and build tasks |
| `licenses/` | Licences for data the site includes |

A new WAD or mod is a new profile in `web/stage.py`.

## Building

To include WhoDunIt, unpack its `whodunit.zip` (from the idgames archive) into
`build/whodunit`. Its authors allow passing it on only unmodified and with
`whodunit.txt`, so the site carries both files as they are.

You need Linux, [pixi](https://pixi.sh), and QCDE installed from Flathub
(`net.qcde.QCDE`), which is where `web/stage.py` finds Freedoom and QCDE.

```bash
git clone --recurse-submodules https://github.com/DaveLearn/qz-web.git
cd qz-web
pixi run -e default build-native      # also makes tools the browser build needs
pixi run -e wasm setup-emsdk          # once
pixi run -e wasm build-wasm
pixi run -e wasm build-wasm-server
pixi run -e wasm serve-web            # http://localhost:8080/
```

`pixi run -e wasm publish-site` builds the public site and pushes it to the
`gh-pages` branch. See [web/README.md](web/README.md) for hosting it elsewhere
and for the page's URL options.

## Licences

The engine's licences are in its own repository. Freedoom's is in `licenses/`,
and [Trystero](https://github.com/dmotz/trystero)'s (WebRTC signalling) is in
`web/vendor/`. WhoDunIt's terms are in its `whodunit.txt`. QCDE belongs to its authors, and none of its files are included
here. This project isn't affiliated with id Software, Bethesda or the QCDE team.
