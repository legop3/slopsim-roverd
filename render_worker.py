"""Godot-only camera renderer, supervised by the Python simulation."""
import asyncio,json,os,struct,time,logging
import numpy as np
from assets import CAT
log=logging.getLogger("slopsim.render")
class Renderer:
    def __init__(self):
        self.proc=None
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
    async def connect(self):
        if self.writer and not self.writer.is_closing(): return
        await self.close()
        self.proc=await asyncio.create_subprocess_exec("godot","--path","/app/godot","--rendering-method","gl_compatibility","--audio-driver","Dummy","--disable-vsync")
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            if self.proc.returncode is not None: raise RuntimeError("Godot exited during startup")
            try:
                self.reader,self.writer=await asyncio.open_connection("127.0.0.1",self.port)
                return
            except OSError: await asyncio.sleep(.2)
        raise RuntimeError("Godot startup timeout")
    async def frame(self,revision,layout,poses,rovers,name):
        try:
            await self.connect()
            request=dict(revision=revision,poses=poses,rovers=rovers,name=name)
            if self.revision!=revision:
                request.update(layout=layout,catalog=CAT)
            data=json.dumps(request,separators=(",",":"),allow_nan=False).encode()
            self.writer.write(struct.pack(">I",len(data))+data)
            await asyncio.wait_for(self.writer.drain(),5)
            size=struct.unpack(">I",await asyncio.wait_for(self.reader.readexactly(4),15))[0]
            w,h=(640,360) if name=="overview" else (rovers[name]["config"]["width"],rovers[name]["config"]["height"])
            if size!=w*h*3: raise RuntimeError(f"Unexpected Godot frame size {size}, expected {w*h*3}")
            pixels=await asyncio.wait_for(self.reader.readexactly(size),10)
            self.revision=revision
            return np.frombuffer(pixels,dtype=np.uint8).reshape(h,w,3)
        except BaseException:
            await self.close()
            raise
