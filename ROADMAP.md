# SlopSim — product completion roadmap

This is the authoritative development checklist for the finished simulator, not a list of speculative future features. Update it in the same commit or pull request as the implementation. Do not mark an item done solely because code exists or CI builds.

## Non-negotiable architecture and scope

- **Never modify MultiRoombaRover (MRR).** Read its protocol and source as needed; maintain compatibility in SlopSim only.
- Godot is the authoritative world, collision, physics and camera engine. No PyBullet or legacy renderer.
- Python handles existing MRR protocol, media transport, configuration and management; Studio is the browser-based editor.
- Use actual supported MRR commands and sensor fields; do not invent protocol extensions.
- Keep multiple rovers in the same shared world. Deploy via Docker/GHCR.
- Prioritize usable, integrated systems over isolated demos and placeholder controls.

## Status baseline

Baseline: `dc0f42cbd4c4be85fa32ae2df10b56959d6ae10d` (2026-12-02). CI passed the container startup, Godot camera, movement and telemetry checks. This does not establish full MRR integration, performance, or long-duration stability.

Legend: [x] = implemented with evidence noted; [ ] = outstanding, partial, or unverified. Partial implementations are described rather than checked off. Do not use subjective percentages as release criteria.

## 1. Graphics and assets

- [x] Godot camera rendering, daylight control, spotlight headlights and raycast laser dot (implementation; basic camera smoke test).
- [ ] GLB/glTF import in Studio: validate self-contained uploads, persist assets, preview and place them, use the same model in Godot and Three.js.
- [ ] Bundled high-quality openly licensed household, workshop and outdoor model library; record source, author, license and attribution for every asset.
- [ ] PBR textures: albedo, normals, roughness, metallic, appropriate UVs; material overrides shared across editor and camera.
- [ ] Realistic floor/wall/ceiling/window/terrain assets; configurable indoor and outdoor lighting.
- [ ] Asset thumbnails, categorized searchable library, import metadata, scale/origin controls.
- [ ] Default furnished house and property with traversable doorways and indoor/outdoor routes.
- [ ] Detailed rover geometry and animation: wheels, brushes, camera servo, headlight and laser.

**Acceptance:** Import a textured model, place and scale it, save/reload, and see matching geometry/materials in both Studio and a rover camera. Default world is explorable and all bundled asset licenses are documented.

## 2. Physics and rover mechanics

- [x] Godot authoritative collision world and stable collision-constrained differential drive; basic forward/stop/odometry runtime test.
- [ ] Design and validate articulated wheel/suspension model (current character body is not a mechanical suspension model).
- [ ] Configurable chassis dimensions, mass, center of gravity, motor torque, wheel radius/track and suspension.
- [ ] Surface-dependent friction, traction, slip, and realistic thresholds, ramps, stairs and uneven terrain.
- [ ] Wheel drops, tip-over, stuck conditions and recovery without artificial pose locking.
- [ ] Imported-model collision shapes: static mesh and suitable dynamic convex representations.
- [ ] Measured wheel rotation/encoder counts, motor load/current and calibrated sensor response.
- [ ] Stable simulation timing independent of rendering load, including pause and time scale.

**Acceptance:** Automated flat-floor rest/drift, straight drive, turning, collision, ramp, slip, cliff, wheel-drop and recovery tests; extended stationary and driving soak test; no unexplained wobble.

## 3. World editor

- [x] Existing move/rotate/scale tools, single-object selection, undo/redo, basic wall drawing, dock editing, named worlds and JSON import/export (implementation).
- [ ] Multiselect, group/ungroup, transform groups, hierarchy, folders and object naming.
- [ ] Copy/paste, duplicate, delete and undo/redo with predictable keyboard shortcuts.
- [ ] Drag/drop placement with ghost preview, snapping, asset thumbnails and collision bounds visualization.
- [ ] Material and texture editing, object friction/mass and interaction properties.
- [ ] Floor, ceiling, terrain, wall, door and window construction tools.
- [ ] Light creation and editing, rover spawn editing and dock orientation/placement.
- [ ] Incremental live edits without resetting unaffected physical objects or rover state.
- [ ] Portable versioned world packages including models, textures, configuration and dependencies.

**Acceptance:** Construct and furnish a multiroom world entirely through Studio, undo/redo grouped changes, edit a running scene without resetting unrelated objects, export/import the complete world on a fresh installation.

## 4. Interactive environments

- [ ] Hinged doors with smooth, collision-aware opening and physical hinge behavior.
- [ ] Automatic doors triggered by proximity.
- [ ] Elevators and moving platforms, floor selection, riders transported correctly.
- [ ] Light switches controlling associated lights.
- [ ] Sliding drawers and other constrained movable objects.
- [ ] Charging dock geometry, directional IR, contact/alignment and reliable docking/undocking.
- [ ] Virtual wall detection verified against MRR sensor semantics (basic directional zone exists).
- [ ] Visible dirt accumulation and brush-driven removal (basic scalar dirt intensity exists).
- [ ] Movable furniture with plausible mass, friction, collision and push behavior.
- [ ] Adjustable ramps and usable transitions.

**Acceptance:** Each interactive object has an editor configuration, working in-world action, appropriate collision behavior and a reproducible test. Rover can navigate through a door, ride a platform and dock.

## 5. Audio

- [x] Studio listening control, Web Audio playback, synthesized motor/brush/collision/song sounds, RTSP speaker receiver and virtual microphone transport (implementation; PCM regression test, not full MRR audio integration).
- [ ] Replace or augment synthetic tones with openly licensed sampled mechanical and environmental sounds; record attribution.
- [ ] Impact sounds driven by contact strength and surface material.
- [ ] Environmental ambience, adjustable volume and sound sources.
- [ ] Spatial audio with distance, direction, wall occlusion and room reverberation.
- [ ] Buffered, timestamped speaker playback without repeating/dropping chunks; bound latency and handle reconnection.
- [ ] Virtual microphones capture the simulated acoustic environment; prevent feedback.
- [ ] Studio listening from either rover or editor camera.
- [ ] End-to-end MRR TTS/horn/speaker/microphone tests.

**Acceptance:** Audibly hear a rover driving, brushing and speaking; another rover hears attenuated/occluded audio through MRR; no persistent feedback, clipping or uncontrolled buffer growth.

## 6. MRR integration

- [ ] Audit every applicable field and command against current read-only MRR rover protocol and sensor decoder; maintain a coverage matrix with supported, intentionally inapplicable and missing entries.
- [ ] Verify drive, dock assist, auto-dock, cancel, undock and movement locks.
- [ ] Verify headlight, laser, servo, brushes, buttons and songs.
- [ ] Verify native sensor types and semantics: bump/wheel drop, cliff/analog, light bump/analog, wall, dirt, IR, encoders, distance/angle, requested and measured velocities, currents/overcurrents, battery, charging, OI, stasis.
- [ ] Realistic battery discharge, charge, temperature and low/critical thresholds.
- [ ] Verify server-streamed TTS/horns, speaker settings and bidirectional audio.
- [ ] Verify WebSocket reconnect, acknowledgments, command results, media recovery and multiple concurrent rovers.
- [ ] Integration test with unmodified MRR; no changes upstream.

**Acceptance:** Existing MRR recognizes and controls multiple simulated rovers with supported telemetry and media, including reconnect and docking scenarios. Document any hardware-specific feature intentionally excluded.

## 7. Performance

- [ ] Independent camera schedules, bounded queues, fair multicamera rendering and reduced copying.
- [ ] GPU rendering deployment support, diagnostics distinguishing hardware from llvmpipe.
- [ ] Verified VAAPI/NVENC encoding options with device configuration; software encode remains available.
- [ ] Configurable graphics quality, shadow detail, resolution, FPS and bitrate.
- [ ] Resource usage, render/encode timing, frame drops, physics tick rate and latency statistics.
- [ ] Maintain consistent physics and control timing under heavy rendering load.
- [ ] Reproducible benchmarks for 1, 2, 4 and 8 rovers; record CPU/GPU/RAM, resolutions, FPS, latency and hardware, especially older dual-Xeon CPU-only hosts.

**Acceptance:** Publish benchmark results and supported quality presets; no unbounded queues, control stalls or silent hardware acceleration failures. Establish measured performance targets before calling this complete.

## 8. Product polish and release

- [ ] Cohesive redesigned Studio UI with clear editor/run modes, responsive panels and accessible controls.
- [ ] First-run setup wizard for server and rover creation.
- [ ] Actionable error messages, health checks and connection/media/performance diagnostics.
- [ ] Complete backup/restore including imported assets, worlds and rover settings.
- [ ] Versioned world/config formats and tested migration from existing installations.
- [ ] Documentation for installation, upgrades, editor, asset import, controls, troubleshooting and hardware acceleration.
- [ ] Automated protocol, physics, rendering, audio, editor, persistence and end-to-end integration tests.
- [ ] Long-duration stability tests and resource leak checks.
- [ ] Release candidate validation on a fresh Docker deployment and an existing data volume.

**Acceptance:** A fresh user can install, configure, construct a world, operate multiple rovers in MRR, listen to them, save/restore and diagnose problems without modifying MRR or manually repairing configuration.

## Suggested delivery order

1. Asset pipeline and shared scene format; editor tools that use it.
2. Stable mechanical physics, sensors and interactive environment mechanisms.
3. Audio pipeline and acoustic simulation.
4. MRR coverage audit and full end-to-end verification.
5. Performance measurements, optimization, UI polish, documentation and release tests.

Work can overlap where dependencies permit. Every feature should include its UI/configuration, runtime behavior, persistence and validation where applicable.

## Definition of done

All applicable unchecked items completed or explicitly agreed out of scope, acceptance criteria demonstrated, CI passing, real unmodified-MRR integration verified, performance and long-duration results recorded, and no known release-blocking defects. Link evidence (test names, commit, CI run, benchmark or documented manual procedure) when marking an item complete. Build success alone is not product completion.

## Implementation log

- Asset pipeline chunk: persistent self-contained GLB uploads, browser GLTFLoader and Godot GLTFDocument import, actual static triangle/dynamic convex collision shapes, content-addressed storage, portable version-1 JSON world packages embedding models, and model storage regression tests. Awaiting CI and visual round-trip validation; checklist remains unchecked until acceptance is demonstrated. External .gltf files, bundled licensed model library, asset thumbnails and full configuration backup are not included.
