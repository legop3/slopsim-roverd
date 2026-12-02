FROM node:22-bookworm-slim AS frontend
WORKDIR /build
RUN npm install --no-save three@0.170.0
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgl1 libegl1 libegl-mesa0 libgl1-mesa-dri libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sim.py server.py assets.py render_worker.py navigation.py sensors.py audio.py /app/
COPY web /app/web
COPY --from=frontend /build/node_modules/three /app/web/vendor/three
RUN useradd -u 10001 -m sim && mkdir /data && chown sim:sim /data
USER sim
ENV DATA_DIR=/data PORT=8080 EGL_PLATFORM=surfaceless SIM_RENDERER=auto
EXPOSE 8080
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=3)"
CMD ["python","-u","server.py"]
