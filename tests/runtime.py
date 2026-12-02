"""Real Godot integration test, run inside the built container with a virtual display."""
import asyncio, sys, math
sys.path.insert(0,"/app")
from sim import World
from server import Rover
from render_worker import Renderer
async def main():
    w=World(dict(floor="#aaaaaa",objects=[],docks=[]))
    r=Rover(dict(name="test",width=320,height=180,enabled=False),[0,0,0])
    w.add(r)
    engine=Renderer()
    async def tick():
        w.control(.05)
        reply=await engine.request(w.generation,w.layout,w.request(),"state")
        w.update(reply)
        await asyncio.sleep(.05)
    try:
        for _ in range(10): await tick()
        r.command(dict(type="drive",driveDirect=dict(left=200,right=200)))
        for _ in range(30): await tick()
        assert r.x>.15,("rover did not advance",r.x)
        assert r.left==200 and r.right==200
        assert r.enc_left>0 and r.enc_right>0
        assert math.isfinite(r.temperature)
        assert abs(r.y)<.05
        frame=await engine.request(w.generation,w.layout,w.request(),"test")
        assert frame.shape==(180,320,3)
        r.stop()
        for _ in range(15): await tick()
        x=r.x
        for _ in range(10): await tick()
        assert abs(r.x-x)<.02,("rover drift",r.x-x)
        print("Real Godot rover movement, telemetry, stop and camera passed")
    finally: await engine.close()
asyncio.run(main())
