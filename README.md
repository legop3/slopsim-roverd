# SlopSim RoverD — Godot world engine

Standalone simulator for MultiRoombaRover. Godot owns the authoritative collision world, rigid props, differential-drive character bodies, raycast sensors, lighting and cameras. Python maintains configuration, protocol and media transport; Three.js provides the browser editor. No PyBullet dependency or legacy renderer. MRR is not modified.

```sh
curl -LO https://raw.githubusercontent.com/legop3/slopsim-roverd/main/compose.yaml
docker compose up -d
```

Open http://localhost:8080. The management API has no authentication; keep it private. Existing JSON worlds and rover configuration are retained; obsolete physicalWheels settings are ignored. Enable speaker/microphone per rover for MRR RTSP audio. Godot runs under Xvfb and may use CPU software graphics. VAAPI/NVENC require host devices and supported drivers.

The stable drive model uses collision-constrained differential-drive motion and simulated wheel odometry rather than articulated suspension. Rigid props receive push forces. The sensor model reports only MRR-native fields. It is not calibrated physical hardware emulation. Imported model packs, actual suspension and full acoustic propagation are not included. The scene editor and persistence are retained. CI builds and runs the container and requests a Godot frame before publication.
