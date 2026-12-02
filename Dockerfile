FROM node:22-bookworm-slim AS frontend
WORKDIR /build
RUN npm install --no-save three@0.170.0
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg curl unzip ca-certificates xvfb xauth libgl1 libegl1 libegl-mesa0 libgl1-mesa-dri libglib2.0-0 libx11-6 libxcursor1 libxinerama1 libxi6 libxrandr2 libxrender1 libxext6 libasound2 libfontconfig1 && rm -rf /var/lib/apt/lists/*
ARG GODOT_VERSION=4.4.1
RUN curl -fL --retry 3 -o /tmp/godot.zip https://github.com/godotengine/godot-builds/releases/download/${GODOT_VERSION}-stable/Godot_v${GODOT_VERSION}-stable_linux.x86_64.zip && unzip /tmp/godot.zip -d /tmp/godot && install -m 755 /tmp/godot/Godot_v${GODOT_VERSION}-stable_linux.x86_64 /usr/local/bin/godot && rm -rf /tmp/godot /tmp/godot.zip
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sim.py server.py assets.py render_worker.py navigation.py sensors.py audio.py modelstore.py /app/
COPY web /app/web
COPY godot /app/godot
COPY start.sh /app/start.sh
COPY --from=frontend /build/node_modules/three /app/web/vendor/three
RUN install -d -m 1777 -o root -g root /tmp/.X11-unix && useradd -u 10001 -m sim && mkdir /data && chown sim:sim /data && chown -R sim:sim /app/godot && chmod 755 /app/start.sh
USER sim
ENV DATA_DIR=/data PORT=8080 SLOPSIM_RENDER_PORT=18892
EXPOSE 8080
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=3)"
CMD ["sh","/app/start.sh"]
