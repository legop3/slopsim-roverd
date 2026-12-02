import asyncio, contextlib, json, math, os, re, time, pathlib, logging, signal
from urllib.parse import urlsplit
from aiohttp import web, ClientSession, WSMsgType
from sim import World, house, clamp
from assets import CAT, instance
from sensors import snapshot
from audio import receive as receive_audio, publish as publish_audio, mix, SAMPLES, RATE
from render_worker import Renderer
import modelstore
from modelstore import catalog_entries

logging.basicConfig(level=logging.INFO)
log=logging.getLogger("slopsim")
DATA=pathlib.Path(os.getenv("DATA_DIR","data"))
DATA.mkdir(parents=True,exist_ok=True)
PATH=DATA/"simulation.json"
DEFAULT=dict(name="virtual-rover",description="SlopSim virtual rover",server="localhost",private=False,color="#4386c6",maxSpeed=300,width=1280,height=720,fps=30,fov=70,rtspPort=8554,enabled=True,encoder='software',bitrate=2500,speakerEnabled=False,microphoneEnabled=False)
def number(v,a,b):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not a<=v<=b: raise ValueError("Invalid number")
    return v
def validate(cfg):
    c={**DEFAULT,**cfg}
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",c["name"]): raise ValueError("Invalid rover name")
    if not re.fullmatch(r"[A-Za-z0-9.:-]{1,253}",c["server"]): raise ValueError("Server must be a hostname or IPv4 address")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}",c["color"]): raise ValueError("Invalid color")
    for k,a,b in [("maxSpeed",1,500),("width",160,1920),("height",120,1080),("fps",1,60),("rtspPort",1,65535)]:
        if type(c[k]) is not int: raise ValueError(k+" must be integer")
        number(c[k],a,b)
    if c["width"]%2 or c["height"]%2: raise ValueError("Video dimensions must be even")
    number(c["fov"],35,110)
    if c["encoder"] not in ("software","vaapi","nvenc"): raise ValueError("Invalid encoder")
    if type(c["bitrate"]) is not int: raise ValueError("Bitrate must be integer")
    number(c["bitrate"],250,20000)
    for k in ("private","enabled","speakerEnabled","microphoneEnabled"):
        if type(c[k]) is not bool: raise ValueError(k+" must be boolean")
    if not isinstance(c["description"],str) or len(c["description"])>256: raise ValueError("Invalid description")
    return {k:c[k] for k in DEFAULT}
def layout_validate(l):
    if not isinstance(l,dict) or len(l["objects"])>500 or len(l["docks"])>50: raise ValueError("Invalid layout")
    def color(v):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}",v): raise ValueError("Invalid color")
    color(l["floor"])
    number(l.get("daylight",1),0,1)
    for o in l["objects"]:
        for k in ("x","y","z"): number(o[k],-20,20)
        for k in ("w","d","h"): number(o[k],.01,40)
        color(o["color"])
        number(o.get("mass",0),0,100)
        number(o.get("friction",.6),0,2)
        number(o.get("restitution",.2),0,1)
        number(o.get("yaw",0),-100,100)
        for k in ("sx","sy","sz"): number(o.get(k,1),.1,10)
        if o.get("asset") and o["asset"] not in CAT and o["asset"] not in catalog_entries(): raise ValueError("Unknown asset")
    for d in l["docks"]:
        for k in ("x","y"): number(d[k],-19,19)
        number(d["yaw"],-100,100)
    return l

class Rover:
    def __init__(self,cfg,pose=None):
        self.cfg=validate(cfg)
        self.x,self.y,self.yaw=pose or [-2,0,0]
        self.left=self.right=self.speed=self.turn=0
        self.bump=self.light=self.docked=self.assist=self.seeking=False
        self.tilt=0; self.battery=100.; self.connected=False; self.media="stopped"
        self.undock=None; self.results=[]; self.last_tts=""; self.task=None; self.video_task=None
        self.proximity={}; self.cliffs={}; self.bump_left=self.bump_right=False
        self.temperature=23.0; self.wheel_current=(0.,0.)
        self.cliff_signals={}; self.wheel_drops={}; self.ir={}
        self.nav_path=[]; self.nav_tick=0.
        self.enc_left=self.enc_right=self.distance=self.angle=0.
        self.latest_frame=None; self.actual_fps=0.; self.render_ms=0.
        self.speaker=dict(volume=50,sync1=False,sync2=False)
        self.audio_task=None; self.mic_task=None; self.audio_frame=None; self.audio_time=0; self.audio_status="disabled"
        self.brushes=dict(main=0,side=0,vacuum=0); self.buttons={k:False for k in ("clean","spot","dock","minute","hour","day","schedule","clock")}
        self.laser=False; self.song_number=0; self.song_until=0; self.dirt=0; self.virtual_wall=False
    def stop(self): self.left=self.right=0
    def control(self,docks,dt=1/60):
        nearest=min(docks,key=lambda d:math.hypot(self.x-d["x"],self.y-d["y"]),default=None)
        dist=math.hypot(self.x-nearest["x"],self.y-nearest["y"]) if nearest else 999
        if self.undock:
            end,cid=self.undock
            if time.monotonic()>=end or dist>.3:
                self.stop(); self.undock=None; self.docked=False
                self.results.append(dict(type="commandResult",id=cid,status="ok"))
        elif dist<.14:
            self.docked=True; self.assist=self.seeking=False; self.stop(); self.tilt=0; self.brushes=dict(main=0,side=0,vacuum=0)
        else:
            self.docked=False
            if self.seeking and nearest:
                path=getattr(self,"nav_path",None)
                if path is not None and not path:
                    self.stop(); return
                tx,ty=path[0] if path else (nearest["x"],nearest["y"])
                angle=math.atan2(ty-self.y,tx-self.x)
                err=math.atan2(math.sin(angle-self.yaw),math.cos(angle-self.yaw))
                v=min(120,dist*350) if abs(err)<.35 else 0
                turn=clamp(err*130,-100,100)
                self.left=v-turn; self.right=v+turn
        # Integrate the same current reported in telemetry (3000 mAh pack).
        amps_ma=500 if self.docked and self.battery<100 else 0 if self.docked else -150-sum(getattr(self,"wheel_current",(0,0)))
        self.battery=clamp(self.battery+amps_ma/3000*100/3600*dt,0,100)
        if self.battery<=0 and not self.docked: self.stop(); self.seeking=False
    def hello(self):
        c=self.cfg; base=f'rtsp://{c["server"]}:{c["rtspPort"]}/{c["name"]}'
        return dict(type="hello",name=c["name"],description=c["description"],color=c["color"],maxWheelSpeed=c["maxSpeed"],private=dict(enabled=c["private"]),headlight=dict(enabled=True,initialOn=self.light),laser=dict(enabled=True,initialOn=self.laser),speaker=self.speaker,cameraServo=dict(enabled=True,minAngle=-45,maxAngle=45,homeAngle=0,nudgeDegrees=5,allowRawPulse=False),media=dict(rtspPort=c["rtspPort"],video=dict(enabled=True,profile="slopsim",publishUrl=base),audioCapture=dict(enabled=c["microphoneEnabled"],profile="slopsim",publishUrl=base+"-audio"),audioPlayback=dict(enabled=c["speakerEnabled"],profile="slopsim",streamUrl=base+"-speaker")))
    def state(self):
        phase="undocking" if self.undock else "charging" if self.docked and self.battery<100 else "docked" if self.docked else "assisting" if self.assist else "seeking" if self.seeking else "idle"
        return dict(type="roverState",state=dict(drivingMode=not(self.docked or self.seeking),dockAssist=self.assist,docking=self.seeking,docked=self.docked,battery=dict(percent=round(self.battery),charging=self.docked and self.battery<100,low=self.battery<=10,critical=self.battery<=2,needsCharge=self.battery<=10),headlightOn=self.light,laserOn=self.laser,speaker=self.speaker,dockingStatus=dict(phase=phase,movementLocked=bool(self.docked or self.undock or self.seeking),cameraLocked=bool(self.assist),error=None)))
    def sensors(self):
        return dict(type="sensor",ts=int(time.time()*1000),sensors=snapshot(self,consume=True))
    def command(self,m):
        t=m["type"]
        if self.undock: raise ValueError("Undock in progress")
        if t=="drive":
            if self.docked or self.seeking or self.battery<=0: raise ValueError("Movement locked")
            lim=min(self.cfg["maxSpeed"],60) if self.assist else self.cfg["maxSpeed"]
            self.left=clamp(number(m["driveDirect"]["left"],-10000,10000),-lim,lim)
            self.right=clamp(number(m["driveDirect"]["right"],-10000,10000),-lim,lim)
        elif t=="headlight":
            action=m["headlight"]["action"]
            if action not in ("on","off","toggle"): raise ValueError("Invalid action")
            self.light=not self.light if action=="toggle" else action=="on"
        elif t=="servo":
            if self.assist: raise ValueError("Camera locked")
            s=m["servo"]; self.tilt=clamp(number(s["angle"] if "angle" in s else self.tilt+s["nudge"],-10000,10000),-45,45)
        elif t=="dockAssist":
            if not self.docked: self.stop(); self.assist=True; self.seeking=False; self.tilt=-45
        elif t=="autoDock":
            self.stop(); self.assist=False; self.seeking=not self.docked
        elif t=="cancelDocking":
            self.stop(); self.assist=self.seeking=False; self.tilt=0
        elif t=="undock":
            self.stop(); self.assist=self.seeking=False; self.tilt=0
            if m.get("backoff",True) and self.docked:
                self.left=self.right=-clamp(m.get("speed",self.cfg["maxSpeed"]),1,self.cfg["maxSpeed"])
                self.undock=(time.monotonic()+3,m["id"])
            else: self.results.append(dict(type="commandResult",id=m["id"],status="ok"))
        elif t=="laser":
            action=m["laser"]["action"]
            if action not in ("on","off","toggle"): raise ValueError("Invalid action")
            self.laser=not self.laser if action=="toggle" else action=="on"
        elif t=="speaker":
            val=m["speaker"]; new=dict(self.speaker)
            for k in ("sync1","sync2"):
                if k in val:
                    if type(val[k]) is not bool: raise ValueError("Invalid speaker flag")
                    new[k]=val[k]
            if "volume" in val:
                if type(val["volume"]) is not int: raise ValueError("Invalid volume")
                new["volume"]=int(number(val["volume"],0,100))
            self.speaker=new
        elif t=="motors":
            if self.docked: raise ValueError("Docked")
            pwm=m["motorPwm"]
            self.brushes={k:int(number(pwm[k],0 if k=="vacuum" else -127,127)) for k in ("main","side","vacuum")}
        elif t=="song":
            song=m["song"]; notes=song["notes"]
            if not 1<=len(notes)<=16: raise ValueError("Invalid note count")
            self.song_number=int(number(song.get("slot",0),0,4))
            self.song_notes=[(int(number(n['note'],0,127)),number(n['duration'],1,255)/64) for n in notes]
            self.song_started=time.monotonic(); self.song_until=self.song_started+sum(d for _,d in self.song_notes)
        elif t=="tts": self.last_tts=m["tts"]["text"]
        else: raise ValueError("Unsupported command: "+t)
    def public(self):
        return dict(config=self.cfg,x=self.x,y=self.y,yaw=self.yaw,connected=self.connected,media=self.media,battery=round(self.battery),docked=self.docked,light=self.light,tilt=self.tilt,lastTts=self.last_tts,audioStatus=self.audio_status,laser=self.laser,z=getattr(self,"z",.08),orientation=getattr(self,"orientation",[0,0,0,1]),sensors=snapshot(self),navPath=getattr(self,"nav_path",[]),actualFps=round(self.actual_fps,1),renderMs=round(self.render_ms,1),proximity=self.proximity,cliffs=self.cliffs)

class Simulation:
    def __init__(self):
        saved=json.loads(PATH.read_text()) if PATH.exists() else {}
        self.world=World(layout_validate(saved.get("layout",house())))
        for item in saved.get("rovers",[]):
            r=Rover(item["config"],item["pose"]); r.battery=item.get("battery",100); r.speaker.update(item.get("speaker",{})); self.world.add(r)
        self.session=None; self.tasks=[]; self.overview=None; self.overview_time=0; self.paused=False; self.speed_factor=1; self.revision=0; self.renderer=Renderer(); self.render_lock=asyncio.Lock(); self.render_backend='Starting renderer'
    def save(self):
        doc=dict(layout=self.world.layout,rovers=[dict(config=r.cfg,pose=[r.x,r.y,r.yaw],battery=r.battery,speaker=r.speaker) for r in self.world.robots.values()])
        tmp=PATH.with_suffix(".tmp"); tmp.write_text(json.dumps(doc,indent=2)); tmp.replace(PATH)
    async def start(self,app):
        self.session=ClientSession()
        self.tasks=[asyncio.create_task(self.physics())]
        for r in self.world.robots.values(): self.start_rover(r)
    def start_rover(self,r):
        if r.cfg["enabled"]:
            r.task=asyncio.create_task(self.connection(r))
            r.video_task=asyncio.create_task(self.video(r))
            if r.cfg["speakerEnabled"]: r.audio_task=asyncio.create_task(receive_audio(r))
            if r.cfg["microphoneEnabled"]: r.mic_task=asyncio.create_task(publish_audio(r,lambda: list(self.world.robots.values())))
    async def stop_rover(self,r):
        tasks=[t for t in (r.task,r.video_task,r.audio_task,r.mic_task) if t]
        for t in tasks: t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        r.audio_status="disabled"; r.audio_frame=None
        r.stop(); r.connected=False
    async def close(self,app):
        for r in self.world.robots.values(): await self.stop_rover(r)
        for t in self.tasks: t.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        self.save(); await self.session.close()
        await self.renderer.close()
    async def frame(self,name):
        # Only one pending render is submitted; snapshot after acquiring the lock.
        async with self.render_lock:
            try:
                frame=await self.renderer.request(self.world.generation,self.world.layout,self.world.request(),name,self.paused,self.speed_factor)
            except Exception as exc:
                self.render_backend='Godot error: '+str(exc)
                log.exception('Camera renderer failed')
                raise
            self.render_backend='Godot 4'
            return frame
    async def physics(self):
        last=time.monotonic(); saved=last
        while True:
            try:
                async with self.render_lock:
                    now=time.monotonic(); dt=min(.2,now-last); last=now
                    if not self.paused:self.world.control(dt*self.speed_factor)
                    state=await self.renderer.request(self.world.generation,self.world.layout,self.world.request(),"state",self.paused,self.speed_factor)
                    self.world.update(state)
                    self.render_backend="Godot 4"
                if now-saved>10:self.save(); saved=now
            except asyncio.CancelledError:raise
            except Exception as exc:
                self.render_backend="Godot error: "+str(exc)
                log.exception("Godot world unavailable")
                for r in self.world.robots.values():r.stop()
                await asyncio.sleep(1)
            await asyncio.sleep(.025)
    async def connection(self,r):
        url=f'ws://{r.cfg["server"]}:65037/rover'
        while True:
            try:
                async with self.session.ws_connect(url,heartbeat=10) as ws:
                    await ws.send_json(r.hello()); await ws.send_json(r.state()); r.connected=True
                    last_state=None; next_sensor=0
                    while True:
                        try: msg=await ws.receive(timeout=.05)
                        except asyncio.TimeoutError: msg=None
                        if msg is not None:
                            if msg.type in (WSMsgType.CLOSED,WSMsgType.CLOSE,WSMsgType.ERROR): break
                            if msg.type==WSMsgType.TEXT:
                                m=json.loads(msg.data)
                                if isinstance(m,dict) and isinstance(m.get("id"),str):
                                    ack=dict(type="ack",id=m["id"],status="ok")
                                    try: r.command(m)
                                    except (ValueError,KeyError,TypeError) as e: ack.update(status="error",error=str(e))
                                    await ws.send_json(ack)
                        state=r.state()
                        if state!=last_state: await ws.send_json(state); last_state=state
                        if time.monotonic()>=next_sensor:
                            await ws.send_json(r.sensors()); next_sensor=time.monotonic()+.1
                        while r.results: await ws.send_json(r.results.pop(0))
            except asyncio.CancelledError: raise
            except Exception as e: log.info("%s control: %s",r.cfg["name"],e)
            finally:
                r.connected=False
                if not r.undock: r.stop(); r.assist=r.seeking=False
            await asyncio.sleep(2)
    async def video(self,r):
        c=r.cfg; url=r.hello()["media"]["video"]["publishUrl"]
        while True:
            proc=None
            try:
                r.media="connecting"
                proc=await asyncio.create_subprocess_exec("ffmpeg","-nostdin","-hide_banner","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f'{c["width"]}x{c["height"]}',"-r",str(c["fps"]),"-i","pipe:0","-an",*encoder_args(c),"-g",str(c["fps"]),"-f","rtsp","-rtsp_transport","tcp",url,stdin=asyncio.subprocess.PIPE)
                while proc.returncode is None:
                    start=time.monotonic()
                    frame=await self.frame(c['name'])
                    r.latest_frame=frame
                    r.render_ms=(time.monotonic()-start)*1000
                    proc.stdin.write(frame.tobytes())
                    await asyncio.wait_for(proc.stdin.drain(),3)
                    r.media="streaming"
                    await asyncio.sleep(max(.001,1/c["fps"]-(time.monotonic()-start)))
                    rate=1/max(.001,time.monotonic()-start)
                    r.actual_fps=rate if not r.actual_fps else .9*r.actual_fps+.1*rate
            except asyncio.CancelledError: raise
            except Exception as e: log.info("%s video: %s",c["name"],e)
            finally:
                r.media="retrying"; r.actual_fps=0
                if proc and proc.returncode is None:
                    proc.kill(); await proc.wait()
            await asyncio.sleep(3)

def encoder_args(c):
    bitrate=str(c["bitrate"])+"k"
    if c["encoder"]=="vaapi":
        return ["-vaapi_device",os.getenv("VAAPI_DEVICE","/dev/dri/renderD128"),"-vf","format=nv12,hwupload","-c:v","h264_vaapi","-bf","0","-b:v",bitrate]
    if c["encoder"]=="nvenc":
        return ["-c:v","h264_nvenc","-preset","p1","-tune","ull","-bf","0","-pix_fmt","yuv420p","-b:v",bitrate]
    return ["-c:v","libx264","-threads","2","-preset","ultrafast","-tune","zerolatency","-pix_fmt","yuv420p","-b:v",bitrate,"-maxrate",bitrate,"-bufsize",bitrate]

def make_app():
    sim=Simulation()
    app=web.Application(client_max_size=140*1024*1024)
    app.on_startup.append(sim.start); app.on_cleanup.append(sim.close)
    routes=web.RouteTableDef()
    @routes.get("/")
    async def index(req): return web.FileResponse(pathlib.Path(__file__).parent/"web/index.html")
    @routes.get("/api/backup")
    async def backup(req):
        sim.save()
        return web.FileResponse(PATH,headers={"Content-Disposition":"attachment; filename=slopsim-backup.json"})
    @routes.post("/api/restore")
    async def restore(req):
        try:
            data=await req.json(); layout=layout_validate(data["layout"])
            new=[]
            if len(data["rovers"])>32: raise ValueError("Too many rovers")
            for item in data["rovers"]:
                pose=item["pose"]
                if len(pose)!=3: raise ValueError("Invalid pose")
                for x in pose: number(x,-20,20)
                r=Rover(item["config"],pose); r.battery=number(item.get("battery",100),0,100)
                speaker=item.get("speaker",{})
                if speaker: r.command(dict(type="speaker",speaker=speaker))
                if any(a.cfg["name"]==r.cfg["name"] for a in new): raise ValueError("Duplicate rover name")
                new.append(r)
            for r in list(sim.world.robots.values()):
                await sim.stop_rover(r); sim.world.remove(r.cfg["name"])
            sim.world.layout=layout; sim.world.build(); sim.revision+=1
            for r in new: sim.world.add(r); sim.start_rover(r)
            sim.save()
            return web.json_response(dict(ok=True))
        except (KeyError,ValueError,TypeError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.post("/api/rovers/{name}/button")
    async def rover_button(req):
        r=sim.world.robots.get(req.match_info["name"])
        if r is None: raise web.HTTPNotFound()
        d=await req.json(); key=d.get("button")
        if key not in r.buttons or type(d.get("pressed")) is not bool: raise web.HTTPBadRequest()
        r.buttons[key]=d["pressed"]
        return web.json_response(dict(ok=True))
    @routes.get("/api/listen/{name}")
    async def listen(req):
        name=req.match_info["name"]
        if name not in sim.world.robots: raise web.HTTPNotFound()
        ws=web.WebSocketResponse(heartbeat=15); await ws.prepare(req)
        deadline=time.monotonic()
        try:
            while not ws.closed and name in sim.world.robots:
                r=sim.world.robots[name]
                await asyncio.wait_for(ws.send_bytes(mix(r,list(sim.world.robots.values()),include_self=True)),.25)
                deadline+=.02
                if deadline<time.monotonic()-.1:deadline=time.monotonic()
                await asyncio.sleep(max(.001,deadline-time.monotonic()))
        except (ConnectionError,asyncio.TimeoutError):pass
        finally:await ws.close()
        return ws
    @routes.get("/health")
    async def health(req): return web.json_response(dict(ok=True))
    @routes.get("/api/live")
    async def live(req):
        return web.json_response(dict(renderer=sim.render_backend,revision=sim.revision,paused=sim.paused,speed=sim.speed_factor,poses=sim.world.poses(),rovers=[r.public() for r in sim.world.robots.values()]))
    @routes.get("/api/state")
    async def state(req): return web.json_response(dict(renderer=sim.render_backend,layout=sim.world.layout,revision=sim.revision,paused=sim.paused,speed=sim.speed_factor,poses=sim.world.poses(),rovers=[r.public() for r in sim.world.robots.values()]))
    @routes.post("/api/rovers")
    async def add(req):
        try:
            data=await req.json(); r=Rover(data["config"],data.get("pose",[-2,0,0]))
            for v in r.x,r.y,r.yaw: number(v,-20,20)
            if r.cfg["name"] in sim.world.robots: raise ValueError("Duplicate name")
            if len(sim.world.robots)>=32: raise ValueError("Maximum 32 rovers")
            sim.world.add(r); sim.start_rover(r); sim.save()
            return web.json_response(r.public())
        except (ValueError,KeyError,TypeError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.put("/api/rovers/{name}")
    async def edit(req):
        r=sim.world.robots.get(req.match_info["name"])
        if not r: raise web.HTTPNotFound()
        try:
            data=await req.json(); cfg=validate(data["config"])
            if cfg["name"]!=r.cfg["name"]: raise ValueError("Name cannot be changed")
            pose=data.get("pose",[r.x,r.y,r.yaw])
            if len(pose)!=3: raise ValueError("Invalid pose")
            for v in pose: number(v,-20,20)
            await sim.stop_rover(r); sim.world.remove(r.cfg["name"])
            r.cfg=cfg; r.x,r.y,r.yaw=pose; r.undock=None; r.docked=r.assist=r.seeking=False
            sim.world.add(r); sim.start_rover(r); sim.save()
            return web.json_response(r.public())
        except (ValueError,KeyError,TypeError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.delete("/api/rovers/{name}")
    async def delete(req):
        r=sim.world.robots.get(req.match_info["name"])
        if not r: raise web.HTTPNotFound()
        await sim.stop_rover(r); sim.world.remove(r.cfg["name"]); sim.save()
        return web.json_response(dict(ok=True))
    @routes.get("/api/assets")
    async def assets(req):
        return web.json_response({**{k:{**a,"object":instance(k,0,0)} for k,a in CAT.items()},**{k:{**a,"model":"/api/models/"+k} for k,a in catalog_entries().items()}})
    @routes.post("/api/models")
    async def upload_model(req):
        try:
            if req.content_length is None or req.content_length>modelstore.MAX_MODEL:raise ValueError("Model too large")
            data=await req.read()
            key=modelstore.register(data,req.query.get("name","Imported model"),json.loads(req.query["dimensions"]))
            return web.json_response(dict(id=key))
        except (ValueError,KeyError,TypeError) as e:raise web.HTTPBadRequest(text=str(e))
    @routes.get("/api/models/{key}")
    async def model(req):
        try:path=modelstore.path_for(req.match_info["key"])
        except ValueError:raise web.HTTPNotFound()
        if not path.is_file():raise web.HTTPNotFound()
        return web.FileResponse(path,headers={"Content-Type":"model/gltf-binary","Cache-Control":"public, max-age=31536000, immutable"})
    @routes.post("/api/world/package/export")
    async def export_package(req):
        try:return web.json_response(modelstore.export_world(layout_validate(await req.json())))
        except (ValueError,KeyError,TypeError) as e:raise web.HTTPBadRequest(text=str(e))
    @routes.post("/api/world/package/import")
    async def import_package(req):
        try:return web.json_response(layout_validate(modelstore.import_world(await req.json())))
        except (ValueError,KeyError,TypeError) as e:raise web.HTTPBadRequest(text=str(e))
    @routes.post("/api/simulation")
    async def simulation(req):
        try:
            d=await req.json()
            if "paused" in d:
                if type(d["paused"]) is not bool: raise ValueError("Invalid pause")
                sim.paused=d["paused"]
            if "speed" in d: sim.speed_factor=number(d["speed"],.25,2)
            return web.json_response(dict(paused=sim.paused,speed=sim.speed_factor))
        except (ValueError,TypeError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.get("/api/worlds")
    async def worlds(req):
        folder=DATA/"worlds"; folder.mkdir(exist_ok=True)
        return web.json_response(sorted(p.stem for p in folder.glob("*.json")))
    @routes.put("/api/worlds/{name}")
    async def save_world(req):
        name=req.match_info["name"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name): raise web.HTTPBadRequest(text="Invalid name")
        folder=DATA/"worlds"; folder.mkdir(exist_ok=True)
        target=folder/(name+".json"); temp=target.with_suffix(".tmp")
        temp.write_text(json.dumps(sim.world.layout)); temp.replace(target)
        return web.json_response(dict(ok=True))
    @routes.get("/api/worlds/{name}")
    async def load_world(req):
        name=req.match_info["name"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name): raise web.HTTPBadRequest()
        target=DATA/"worlds"/(name+".json")
        if not target.exists(): raise web.HTTPNotFound()
        return web.json_response(json.loads(target.read_text()))
    @routes.post("/api/objects/{index}/action")
    async def object_action(req):
        try:
            i=int(req.match_info["index"])
            if i<0: raise ValueError("Invalid object")
            o=sim.world.layout["objects"][i]
            if o.get("asset")!="door": raise ValueError("Object is not a door")
            # Pivot about the left edge, maintaining the hinge position.
            a=o.get("yaw",0); delta=-math.pi/2 if o.get("open",False) else math.pi/2
            hx=o["x"]-.425*math.cos(a); hy=o["y"]-.425*math.sin(a)
            a+=delta; o.update(x=hx+.425*math.cos(a),y=hy+.425*math.sin(a),yaw=a,open=not o.get("open",False))
            sim.world.build()
            sim.revision+=1; sim.save()
            return web.json_response(o)
        except (ValueError,IndexError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.get("/api/world/default")
    async def default_world(req): return web.json_response(house())
    @routes.put("/api/world")
    async def world(req):
        try:
            layout=layout_validate(await req.json()); sim.world.apply_layout(layout); sim.revision+=1; sim.save()
            return web.json_response(dict(ok=True))
        except (ValueError,KeyError,TypeError) as e: raise web.HTTPBadRequest(text=str(e))
    @routes.post("/api/rovers/{name}/reset")
    async def reset_rover(req):
        r=sim.world.robots.get(req.match_info["name"])
        if not r: raise web.HTTPNotFound()
        r.stop(); r.assist=r.seeking=False; r.undock=None; r.battery=100
        sim.world.reset(r)
        sim.save()
        return web.json_response(dict(ok=True))
    @routes.get("/api/view/{name}")
    async def view(req):
        # Portable uncompressed BMP, no image library needed.
        import struct
        name=req.match_info["name"]
        if name=="overview":
            if sim.overview is None or time.monotonic()-sim.overview_time>2:
                sim.overview=await sim.frame("overview"); sim.overview_time=time.monotonic()
            a=sim.overview
        elif name in sim.world.robots:
            r=sim.world.robots[name]; a=r.latest_frame if r.latest_frame is not None else await sim.frame(name)
        else: raise web.HTTPNotFound()
        h,w,_=a.shape; stride=(w*3+3)&~3
        pixels=b"".join(row[:,::-1].tobytes()+b"\0"*(stride-w*3) for row in a[::-1])
        hdr=struct.pack("<2sIHHI",b"BM",54+len(pixels),0,0,54)+struct.pack("<IiiHHIIiiII",40,w,h,1,24,0,len(pixels),2835,2835,0,0)
        return web.Response(body=hdr+pixels,content_type="image/bmp",headers={"Cache-Control":"no-store"})
    app.add_routes(routes)
    app.router.add_static("/static/",pathlib.Path(__file__).parent/"web")
    return app
if __name__=="__main__": web.run_app(make_app(),host="0.0.0.0",port=int(os.getenv("PORT","8080")))
