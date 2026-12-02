"""Godot-only camera renderer, supervised by the Python simulation."""
import asyncio,json,os,struct,time,logging
import numpy as np
from assets import CAT
from modelstore import catalog_entries
log=logging.getLogger("slopsim.render")
class Renderer:
    def __init__(self):
        self.proc=None
        self.xproc=None
        self.reader=None
        self.writer=None
        self.revision=None
        self.port=int(os.getenv("SLOPSIM_RENDER_PORT","18892"))
    async def close(self):
        if self.writer:
            self.writer.close()
            try: await self.writer.wait_closed()
            except OSError: pass
        self.reader=self.writer=None
        self.revision=None
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            try: await asyncio.wait_for(self.proc.wait(),3)
            except asyncio.TimeoutError:
                self.proc.kill(); await self.proc.wait()
        self.proc=None
        if self.xproc and self.xproc.returncode is None:
            self.xproc.terminate()
            await self.xproc.wait()
        self.xproc=None
    async def connect(self):
        if self.writer and not self.writer.is_closing(): return
        await self.close()
        # The API must not depend on xvfb-run succeeding at container entry.
        display=os.getenv("DISPLAY")
        if not display:
            display=":91"
            self.xproc=await asyncio.create_subprocess_exec("Xvfb",display,"-screen","0","1280x720x24","-nolisten","tcp","-ac")
            for _ in range(50):
                if self.xproc.returncode is not None: raise RuntimeError("Xvfb exited during startup")
                if os.path.exists("/tmp/.X11-unix/X91"): break
                await asyncio.sleep(.1)
            else: raise RuntimeError("Xvfb startup timeout")
        env={**os.environ,"DISPLAY":display}
        log.info("Starting Godot on display %s",display)
        self.proc=await asyncio.create_subprocess_exec("godot","--path","/app/godot","--rendering-method","gl_compatibility","--audio-driver","Dummy","--disable-vsync",env=env)
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            if self.proc.returncode is not None: raise RuntimeError("Godot exited during startup")
            try:
                self.reader,self.writer=await asyncio.open_connection("127.0.0.1",self.port)
                return
            except OSError: await asyncio.sleep(.2)
        raise RuntimeError("Godot startup timeout")
    async def request(self,revision,layout,rovers,name,paused=False,speed=1):
        try:
            await self.connect()
            request=dict(revision=revision,rovers=rovers,name=name,paused=paused,speed=speed)
            if self.revision!=revision: request.update(layout=layout,catalog={**CAT,**catalog_entries()})
            data=json.dumps(request,separators=(",",":"),allow_nan=False).encode()
            self.writer.write(struct.pack(">I",len(data))+data)
            await asyncio.wait_for(self.writer.drain(),5)
            size=struct.unpack(">I",await asyncio.wait_for(self.reader.readexactly(4),15))[0]
            if not 0<size<=16777216: raise RuntimeError("Invalid Godot response size")
            data=await asyncio.wait_for(self.reader.readexactly(size),10)
            self.revision=revision
            if name=="state": return json.loads(data)
            w,h=(640,360) if name=="overview" else (rovers[name]["config"]["width"],rovers[name]["config"]["height"])
            if size!=w*h*3: raise RuntimeError("Invalid Godot frame size")
            return np.frombuffer(data,dtype=np.uint8).reshape(h,w,3)
        except BaseException:
            await self.close()
            raise
