"""Bounded live audio bridge. Each virtual speaker receives the actual MRR mix."""
import asyncio, math, time, logging
import numpy as np
RATE=48000
SAMPLES=960
BYTES=SAMPLES*2
log=logging.getLogger("slopsim.audio")
async def terminate(proc):
    if proc and proc.returncode is None:
        proc.kill()
        await proc.wait()
async def receive(r):
    url=r.hello()["media"]["audioPlayback"]["streamUrl"]
    while True:
        proc=None
        try:
            r.audio_status="connecting"
            proc=await asyncio.create_subprocess_exec("ffmpeg","-nostdin","-loglevel","error","-rtsp_transport","tcp","-i",url,"-vn","-ac","1","-ar",str(RATE),"-f","s16le","pipe:1",stdout=asyncio.subprocess.PIPE)
            while True:
                data=await asyncio.wait_for(proc.stdout.readexactly(BYTES),10)
                r.audio_frame=np.frombuffer(data,dtype="<i2").copy()
                r.audio_time=time.monotonic()
                r.audio_status="receiving"
        except asyncio.CancelledError: raise
        except Exception as e: log.info("%s speaker: %s",r.cfg["name"],e)
        finally:
            r.audio_status="retrying"; r.audio_frame=None
            await terminate(proc)
        await asyncio.sleep(2)
def mix(listener,rovers,now=None):
    now=time.monotonic() if now is None else now
    pcm=np.zeros(SAMPLES,dtype=np.float32)
    for source in rovers:
        if source is listener: continue
        frame=getattr(source,"audio_frame",None)
        if frame is None or now-getattr(source,"audio_time",0)>.12: continue
        dist=math.hypot(source.x-listener.x,source.y-listener.y)
        gain=(source.speaker["volume"]/100)/(1+dist*dist)
        pcm+=frame.astype(np.float32)*gain
    return np.clip(pcm,-32768,32767).astype("<i2").tobytes()
async def publish(r,rovers):
    url=r.hello()["media"]["audioCapture"]["publishUrl"]
    while True:
        proc=None
        try:
            proc=await asyncio.create_subprocess_exec("ffmpeg","-nostdin","-loglevel","error","-f","s16le","-ar",str(RATE),"-ac","1","-i","pipe:0","-c:a","libopus","-b:a","48k","-application","lowdelay","-f","rtsp","-rtsp_transport","tcp",url,stdin=asyncio.subprocess.PIPE)
            next_tick=time.monotonic()
            while proc.returncode is None:
                proc.stdin.write(mix(r,rovers()))
                await asyncio.wait_for(proc.stdin.drain(),2)
                next_tick+=.02
                if next_tick<time.monotonic()-.1: next_tick=time.monotonic()
                await asyncio.sleep(max(.001,next_tick-time.monotonic()))
        except asyncio.CancelledError: raise
        except Exception as e: log.info("%s microphone: %s",r.cfg["name"],e)
        finally: await terminate(proc)
        await asyncio.sleep(2)
