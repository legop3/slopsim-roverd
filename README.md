# SlopSim RoverD — Godot world engine

Standalone simulator for MultiRoombaRover. Godot owns the authoritative collision world, rigid props, differential-drive character bodies, raycast sensors, lighting and cameras. Python maintains configuration, protocol and media transport; Three.js provides the browser editor. No PyBullet dependency or legacy renderer. MRR is not modified.

```sh
curl -LO https://raw.githubusercontent.com/legop3/slopsim-roverd/main/compose.yaml
docker compose up -d
```

Open http://localhost:8080. The management API has no authentication; keep it private. Existing JSON worlds and rover configuration are retained; obsolete physicalWheels settings are ignored. Enable speaker/microphone per rover for MRR RTSP audio. Godot runs under Xvfb and may use CPU software graphics. VAAPI/NVENC require host devices and supported drivers.

The stable drive model uses collision-constrained differential-drive motion and simulated wheel odometry rather than articulated suspension. Rigid props receive push forces. The sensor model reports only MRR-native fields. It is not calibrated physical hardware emulation. Imported model packs, actual suspension and full acoustic propagation are not included. The scene editor and persistence are retained. CI builds and runs the container and requests a Godot frame before publication.

### Studio audio and construction

Select a rover and click Listen to rover to hear its live speaker stream plus synthesized motor, brush, collision and song sounds. Virtual microphones use the same mechanical sound mixer; they exclude their own MRR speaker to prevent feedback. The browser uses a bounded Web Audio playback queue. Scene tools now include scale, two-click wall drawing and charging dock editing. Floor texture is procedural. This is synthesized audio, not sampled recordings or a full acoustic simulation. Imported assets and articulated suspension remain outstanding.

## Development roadmap

See [ROADMAP.md](ROADMAP.md) for the tracked product completion checklist, acceptance criteria, and release requirements. Update the roadmap with each implementation change.

### Importing models and portable worlds

Use **Import GLB model** in the asset library. Export self-contained, uncompressed glTF 2.0 binary files from your modeling application (embedded textures, no external URIs, maximum 20 MiB). Models retain their embedded materials, are centered horizontally and grounded at their lowest point. Set mass to zero for static triangle collision geometry or positive for convex dynamic collisions. Models persist in the data volume. Export creates a versioned JSON world package with referenced GLB files embedded; Import restores those files and stages the layout for Apply scene. Older plain JSON worlds remain supported. The existing configuration backup does not yet include model files; preserve the Docker data volume as well.
