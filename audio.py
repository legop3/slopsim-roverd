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
def mix(listener,rovers,now=None,include_self=False):
    now=time.monotonic() if now is None else now
    pcm=np.zeros(SAMPLES,dtype=np.float32)
    for source in rovers:
        own=source is listener
        dist=math.hypot(source.x-listener.x,source.y-listener.y)
        attenuation=1/(1+dist*dist)
        t=now+np.arange(SAMPLES,dtype=np.float64)/RATE
        speed=(abs(source.left)+abs(source.right))/2
        brush=sum(abs(v) for v in source.brushes.values())/381
        motor=np.zeros(SAMPLES)
        if speed>1:
            freq=65+speed*.7
            motor+=(np.sin(2*np.pi*freq*t)+.35*np.sin(4*np.pi*freq*t))*min(650,speed*2)
        if brush>0:
            motor+=np.sin(2*np.pi*230*t)*brush*900+np.sin(2*np.pi*460*t)*brush*180
        if source.bump_left or source.bump_right:
            motor+=np.sin(2*np.pi*52*t)*np.maximum(0,np.sin(2*np.pi*7*t))*350
        elapsed=now-getattr(source,"song_started",0)
        for note,duration in getattr(source,"song_notes",[]):
            if 0<=elapsed<duration:
                if note>=31:
                    motor+=np.sin(2*np.pi*440*2**((note-69)/12)*t)*2000
                break
            elapsed-=duration
        pcm+=motor*attenuation
        frame=getattr(source,"audio_frame",None)
        if own and not include_self:continue
        if frame is not None and now-getattr(source,"audio_time",0)<=.12:
            pcm+=frame.astype(np.float32)*attenuation*source.speaker["volume"]/100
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
