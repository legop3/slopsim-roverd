# SlopSim RoverD

A standalone shared 3D rover simulator for MultiRoombaRover. **MRR is read-only upstream; no modifications required or permitted.**

## Run

```sh
curl -LO https://raw.githubusercontent.com/legop3/slopsim-roverd/main/compose.yaml
docker compose up -d
```

Open http://localhost:8080 (for a remote host, SSH port forward or explicitly change the bind address). The management API has no authentication; keep it on a trusted private network. Create rovers using the browser and enter the MRR server's hostname or IP. Each name must be unique across real and simulated rovers.

MRR control uses TCP 65037 and RTSP publishing defaults to TCP 8554. No inbound rover ports are needed. Each rover publishes at its own name and has its own WebSocket session. A single PyBullet DIRECT world handles physical collisions and camera rendering; software rendering requires no GPU or display server. FFmpeg publishes low-latency H.264. New rovers default to 1280x720 at 30 FPS; existing settings are retained. Up to 1920x1080 at 60 FPS is configurable, not guaranteed. UI reports actual frame rate and render time. EGL/OpenGL is attempted automatically; Mesa software rendering or TinyRenderer can be used without a GPU. Set SIM_RENDERER=tiny to force the fallback. For Intel/AMD GPU acceleration, pass /dev/dri into the container and grant the container user access to the render node (group_add with the host render group GID).

## Features

- Shared rigid-body furnished environment, independently driven differential-drive robots and separate rendered cameras.
- Control hello, reconnect, sensor snapshots, complete operational state, drive, tilt, light state and docking commands.
- Persistent layout, configuration, poses and battery; browser CRUD, overhead plan, rendered preview and JSON layout editor.
- Docker build, unit tests and GHCR publishing on main and version tags.

## Current limitations

The renderer supports EGL and a CPU fallback. Physics uses force-based traction and contact resolution; sensors include six directional proximity rays, four downward cliff rays, directional bump contacts and measured encoder counts. Furniture includes movable clutter. Existing worlds are not overwritten: use Load improved house then Apply world in the editor to replace the layout. Headlight changes ambient camera brightness rather than projecting a physical spotlight. Auto-docking uses approximate grid navigation. The browser includes a Three.js graphical editor. No speaker playback, microphone capture, raw Roomba serial commands, or MRR remote management channel. TTS metadata is retained for display only. These unsupported capabilities are not advertised. No claim of live MRR integration validation until tested against a running server.

## Local development

```sh
docker build -t slopsim .
docker run --rm -p 127.0.0.1:8080:8080 -v slopsim-data:/data slopsim
docker run --rm -v "$PWD/tests:/tests:ro" slopsim python -m unittest discover -s /tests -v
```

The protocol reference is [MRR rover protocol](https://github.com/legop3/MultiRoombaRover/blob/main/docs/rover-protocol.md). Custom clients must track changes upstream.

## Studio redesign

The browser now uses a locally bundled Three.js editor with orbit controls, selection, move/rotate gizmos, snapping, undo/redo, duplication, object properties, asset search, world import/export and named world saves. Scene changes are staged until Apply scene; this rebuilds physics and is not a seamless live edit. Existing saved layouts are preserved; select Default house and Apply scene for the new furnished template. Procedural compound assets have matching collision and visual shapes; movable props include balls, chairs and crates. The library is original procedural geometry, not imported photorealistic models. A dedicated spawned renderer process mirrors physics snapshots, keeping camera rendering outside the asyncio control/physics loop. The renderer uses a single bounded in-flight request, so cameras share its capacity. PyBullet remains the server engine; Gazebo migration, articulated wheel models, spatial sound and interactive jointed doors are not implemented. No MRR changes.

## Additional simulation features

Obstacle-aware grid A* docking approach (approximate footprint clearance, not guaranteed in narrow spaces), camera orientation follows physical body attitude, configurable object friction and restitution, staged daylight settings, add-dock tool, manual door toggle (instant pivot, not a dynamic hinge), additional workshop/bathroom/outdoor assets and downloadable active configuration backup. Studio displays the same sensor snapshot sent to MRR. No automatic backup restore yet.

### MRR sensor coverage

Direct JSON follows the upstream sensorDecoder.js and rover-protocol.md. Simulated fields include directional bumpers, wheel-drop support rays (not physical suspension), cliff booleans and analog reflectance, six light bumper signals, wall signal, dock IR identifiers, distance/angle increments, encoders, measured/requested wheel speeds, estimated motor currents and overcurrent, battery current/charge/voltage/temperature, charging source/state, OI mode and stasis. The same fields are shown in Studio. Currents, temperature, reflectance and IR are approximate simulation models, not calibrated hardware emulation. No LiDAR or IMU telemetry is generated. Reserved OI fields, dirt detection, virtual-wall transmitters, buttons, songs, brush currents, stream packet count and legacy Drive radius/velocity are omitted until modeled; unknown values are not fabricated. No MRR changes.

## Extended MRR controls and physics

Existing rovers retain force-based drive; enable physicalWheels to try an experimental articulated two-wheel chassis with passive caster supports. Encoder counts and estimated motor current are taken from joint state in that mode. Select encoder software, vaapi or nvenc and bitrate (kbps); hardware modes require appropriate host devices/drivers and FFmpeg support. Added native MRR virtual-wall and dirt-patch objects, brush PWM/current estimates, momentary button controls, speaker settings, laser state and song timing diagnostics. Song timing is not audible playback; laser has no rendered beam yet; brush cleaning is a local dirt-intensity model, not a mechanical brush. Restore backup replaces active world and all rover configurations after validation. Hardware encoding and articulated chassis are experimental and need runtime validation.

Object-only scene commits now retain unchanged physics bodies and rover bodies; changing the ground color or dock list still rebuilds the scene. Assets can be dragged from the library onto the viewport. Live polling no longer sends the complete static layout on every update. Rover recovery can upright and recharge a selected rover. These changes do not implement arbitrary imported meshes, a new rendering engine, spatial audio or jointed environment mechanisms.

## Virtual audio

Enable speakerEnabled to subscribe continuously to MRR's existing /name-speaker RTSP stream; enable microphoneEnabled to publish a mono 48 kHz Opus virtual microphone at /name-audio. The microphone mixes nearby simulated speakers with distance attenuation and per-speaker volume, excludes self, and drops stale audio. This is a simple spatial mixer, not acoustic propagation or wall occlusion. No host audio device or new MRR protocol is required. Both options default off. Speaker PCM is consumed by other simulated rovers rather than played through the host's sound card. The live RTSP path requires integration testing.

## Godot renderer

Camera rendering now runs exclusively in Godot 4.4.1 (OpenGL compatibility renderer), under Xvfb in Docker. PyBullet remains physics-only. The renderer receives snapshots over a private loopback TCP connection and returns raw RGB frames to FFmpeg. Scene geometry, physical poses, daylight and camera attitude are synchronized; rover headlights are real spotlights and laser dots use physics ray intersections. No alternate camera renderer is maintained. Xvfb can use Mesa software GL; GPU acceleration depends on host/display driver configuration and has not been validated. The old EGL/TinyRenderer instructions above are superseded. Imported asset packs and arbitrary model importing are not included in this change.
