// Runs the server-only engine (q-zandronum-server) in a Web Worker for the
// player hosting a multiplayer game.
//
// Messages in:
//   {type: 'start', build, files: [{path, blob}], args: [...]}
//       files are Blobs/Files (e.g. straight from the page's OPFS cache);
//       they're mounted with WORKERFS, which reads them on demand instead
//       of copying hundreds of MB into the worker's memory.
//   {type: 'command', text}   a server console command
//   {type: 'packet', from, data}   a game packet for the server
// (and out: {type: 'packet', to, data} for each packet the server sends)
// Messages out:
//   {type: 'log', text}       console output
//   {type: 'started'} / {type: 'error', text}

let Module = null;

// Loop timing, for {type: 'stats'}: the engine's main loop runs on
// setTimeout here, so time each timer callback.
const loopStats = { calls: 0, busy: 0, max: 0, slow: 0, since: performance.now() };
{
  const st = self.setTimeout.bind(self);
  self.setTimeout = (fn, ms, ...a) => st(() => {
    const t0 = performance.now();
    fn(...a);
    const d = performance.now() - t0;
    loopStats.calls++; loopStats.busy += d;
    if (d > loopStats.max) loopStats.max = d;
    if (d > 28) loopStats.slow++;
  }, ms);
}

function log(text) { postMessage({ type: 'log', text }); }

// WORKERFS reads each request with its own synchronous Blob slice, and the
// engine makes many small reads, which is very slow on large pk3s (texture
// setup for QCDE took minutes). Read 1 MB blocks instead, keeping the most
// recently used 64 MB.
function addReadCache(WORKERFS) {
  const BLOCK = 1 << 20, MAX_BLOCKS = 64;
  const cache = new Map();   // "<blob id>:<block>" -> Uint8Array, in LRU order
  const ids = new WeakMap();
  let nextId = 0;
  function block(blob, n) {
    if (!ids.has(blob)) ids.set(blob, nextId++);
    const key = ids.get(blob) + ':' + n;
    let data = cache.get(key);
    if (data) { cache.delete(key); cache.set(key, data); return data; }
    data = new Uint8Array(WORKERFS.reader.readAsArrayBuffer(blob.slice(n * BLOCK, (n + 1) * BLOCK)));
    cache.set(key, data);
    if (cache.size > MAX_BLOCKS) cache.delete(cache.keys().next().value);
    return data;
  }
  WORKERFS.stream_ops.read = (stream, buffer, offset, length, position) => {
    const blob = stream.node.contents;
    if (position >= stream.node.size) return 0;
    const end = Math.min(position + length, stream.node.size);
    let done = 0;
    while (position + done < end) {
      const at = position + done;
      const data = block(blob, Math.floor(at / BLOCK));
      const from = at % BLOCK;
      const n = Math.min(data.length - from, end - at);
      buffer.set(data.subarray(from, from + n), offset + done);
      done += n;
    }
    return done;
  };
}

async function start({ build, files, args }) {
  const v = build ? `?v=${build}` : '';
  importScripts('q-zandronum-server.js' + v);
  Module = await createQZServer({
    print: log,
    printErr: log,
    locateFile: (p) => p + v,
  });
  const FS = Module.FS;
  addReadCache(Module.WORKERFS);

  // Packet bridge (see network.cpp and qznet.js): the page routes packets.
  Module.qznet = {
    inbox: [],
    localAddr: '10.0.0.1:10666',
    send: (to, data) => postMessage({ type: 'packet', to, data }, [data.buffer]),
  };

  // Mount every file under /gamedata, then link each to the path the engine
  // expects (e.g. /q-zandronum.pk3, /data/freedoom2.wad).
  FS.mkdir('/gamedata');
  FS.mount(Module.WORKERFS, {
    blobs: files.map((f, i) => ({ name: `${i}-${f.path.split('/').pop()}`, data: f.blob })),
  }, '/gamedata');
  files.forEach((f, i) => {
    const dir = f.path.substring(0, f.path.lastIndexOf('/'));
    if (dir) FS.mkdirTree(dir);
    FS.symlink(`/gamedata/${i}-${f.path.split('/').pop()}`, f.path);
  });

  postMessage({ type: 'started' });
  log('server args: ' + args.join(' '));
  Module.callMain(args);
}

onmessage = (e) => {
  const msg = e.data;
  if (msg.type === 'start') {
    start(msg).catch((err) => postMessage({ type: 'error', text: String(err && err.stack || err) }));
  } else if (msg.type === 'packet') {
    if (Module && Module.qznet) Module.qznet.inbox.push({ from: msg.from, data: msg.data });
  } else if (msg.type === 'stats') {
    const secs = (performance.now() - loopStats.since) / 1000;
    postMessage({ type: 'stats', calls: loopStats.calls, perSec: +(loopStats.calls / secs).toFixed(1),
                  busyPct: +(100 * loopStats.busy / (secs * 1000)).toFixed(1), maxMs: +loopStats.max.toFixed(1), over28ms: loopStats.slow });
    Object.assign(loopStats, { calls: 0, busy: 0, max: 0, slow: 0, since: performance.now() });
  } else if (msg.type === 'command' && Module) {
    Module.ccall('qz_command', null, ['string'], [msg.text]);
  }
};
