// Packet routing for browser multiplayer.
//
// The engine can't use UDP in a browser, so each engine instance gets a
// Module.qznet bridge (see network.cpp): packets out go to qznet.send(addr,
// data) and packets in are pushed onto qznet.inbox. Addresses are virtual:
//
//   10.0.0.1:10666   the server, in a Web Worker on the host's page
//   10.0.0.2:10667   the host's own client
//   10.0.1.N:10667   remote players, one per WebRTC data channel
//
// On the host page, QZHostRouter connects the host's client, the server
// Worker and every remote player's channel. On a guest page, QZGuestLink
// sends everything the client sends over the channel to the host, and
// delivers what comes back as if from the server.

const QZ_SERVER_ADDR = '10.0.0.1:10666';
const QZ_HOST_CLIENT_ADDR = '10.0.0.2:10667';

function qzAttachNet(Module, localAddr, send) {
  Module.qznet = { inbox: [], localAddr, send };
  return Module.qznet;
}

class QZHostRouter {
  constructor(worker, clientModule) {
    this.worker = worker;
    this.peers = new Map();   // virtual address -> RTCDataChannel
    this.nextGuest = 1;
    this.client = clientModule
      ? qzAttachNet(clientModule, QZ_HOST_CLIENT_ADDR, (to, data) => this.toServer(QZ_HOST_CLIENT_ADDR, data))
      : null;
    worker.addEventListener('message', (e) => {
      if (e.data.type === 'packet') this.fromServer(e.data.to, e.data.data);
    });
  }

  toServer(from, data) {
    this.worker.postMessage({ type: 'packet', from, data }, [data.buffer]);
  }

  fromServer(to, data) {
    if (to === QZ_HOST_CLIENT_ADDR) {
      if (this.client) this.client.inbox.push({ from: QZ_SERVER_ADDR, data });
      return;
    }
    const ch = this.peers.get(to);
    if (ch && ch.readyState === 'open') ch.send(data);
  }

  // A remote player's game channel (unordered, no retransmits). Returns the
  // virtual address the server will see them as.
  addPeer(channel) {
    const addr = `10.0.1.${this.nextGuest++}:10667`;
    channel.binaryType = 'arraybuffer';
    this.peers.set(addr, channel);
    channel.addEventListener('message', (e) => this.toServer(addr, new Uint8Array(e.data)));
    return addr;
  }

  removePeer(addr) {
    this.peers.delete(addr);
  }
}

class QZGuestLink {
  constructor(clientModule, channel) {
    channel.binaryType = 'arraybuffer';
    this.channel = channel;
    this.client = qzAttachNet(clientModule, '10.0.1.0:10667', (to, data) => {
      if (channel.readyState === 'open') channel.send(data);
    });
    channel.addEventListener('message', (e) => {
      this.client.inbox.push({ from: QZ_SERVER_ADDR, data: new Uint8Array(e.data) });
    });
  }
}

// Options in a game profile that only the client takes.
const QZ_CLIENT_ONLY_ARGS = { '-width': 1, '-height': 1, '+fullscreen': 1, '+vid_renderer': 1, '+snd_backend': 1, '-warp': 1, '+map': 1 };

// Server arguments from a profile's client arguments.
function qzServerArgs(profileArgs, map, extra) {
  const args = [];
  for (let i = 0; i < profileArgs.length; i++) {
    const skip = QZ_CLIENT_ONLY_ARGS[profileArgs[i]];
    if (skip !== undefined) { i += skip; continue; }
    args.push(profileArgs[i]);
  }
  args.push('+map', map);
  if (extra) args.push(...extra);
  return args;
}

// Client arguments for joining: no -warp/+map, connect to the server instead.
function qzJoinArgs(clientArgs) {
  const args = [];
  for (let i = 0; i < clientArgs.length; i++) {
    if (clientArgs[i] === '-warp' || clientArgs[i] === '+map') { i++; continue; }
    args.push(clientArgs[i]);
  }
  args.push('+connect', QZ_SERVER_ADDR);
  return args;
}
