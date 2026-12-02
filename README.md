# SlopSim RoverD

A standalone shared 3D rover simulator for MultiRoombaRover. **MRR is read-only upstream; no modifications required or permitted.**

## Run

```sh
curl -LO https://raw.githubusercontent.com/legop3/slopsim-roverd/main/compose.yaml
docker compose up -d
```

Open http://localhost:8080 (for a remote host, SSH port forward or explicitly change the bind address). The management API has no authentication; keep it on a trusted private network. Create rovers using the browser and enter the MRR server's hostname or IP. Each name must be unique across real and simulated rovers.

MRR control uses TCP 65037 and RTSP publishing defaults to TCP 8554. No inbound rover ports are needed. Each rover publishes at its own name and has its own WebSocket session. A single PyBullet DIRECT world handles physical collisions and camera rendering; software rendering requires no GPU or display server. FFmpeg publishes low-latency H.264. Start with 640x360 at 15 FPS and lower settings if CPU is constrained.

## Features

- Shared rigid-body furnished environment, independently driven differential-drive robots and separate rendered cameras.
- Control hello, reconnect, sensor snapshots, complete operational state, drive, tilt, light state and docking commands.
- Persistent layout, configuration, poses and battery; browser CRUD, overhead plan, rendered preview and JSON layout editor.
- Docker build, unit tests and GHCR publishing on main and version tags.

## Current limitations

The initial implementation uses CPU rendering and primitive furniture. Headlight changes ambient camera brightness rather than projecting a physical spotlight. Auto-docking steers directly toward the nearest dock, without obstacle-aware path planning. The browser editor is JSON-based, not a graphical 3D editor; the overview is a fixed rendered camera. No speaker playback, microphone capture, raw Roomba serial commands, or MRR remote management channel. TTS metadata is retained for display only. These unsupported capabilities are not advertised. No claim of live MRR integration validation until tested against a running server.

## Local development

```sh
docker build -t slopsim .
docker run --rm -p 127.0.0.1:8080:8080 -v slopsim-data:/data slopsim
docker run --rm -v "$PWD/tests:/tests:ro" slopsim python -m unittest discover -s /tests -v
```

The protocol reference is [MRR rover protocol](https://github.com/legop3/MultiRoombaRover/blob/main/docs/rover-protocol.md). Custom clients must track changes upstream.
