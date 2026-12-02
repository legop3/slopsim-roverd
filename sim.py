"""Scene registry and protocol-side navigation. Physics belongs exclusively to Godot."""
import math
from assets import furnished
from navigation import plan
def clamp(v,a,b): return max(a,min(b,v))
def box(x,y,w,d,h,color,z=None): return dict(x=x,y=y,w=w,d=d,h=h,color=color,z=h/2 if z is None else z)
def house(): return furnished()
class World:
    def __init__(self,layout):
        self.layout=layout; self.robots={}; self._poses=[]; self.generation=0
        self.build()
    def build(self):
        self.generation+=1
        self._poses=[[[o["x"],o["y"],o["z"]],[0,0,math.sin(o.get("yaw",0)/2),math.cos(o.get("yaw",0)/2)]] for o in self.layout["objects"]]
    def apply_layout(self,layout):
        self.layout=layout; self.build()
    def add(self,r):
        self.generation_counter=getattr(self,"generation_counter",0)+1
        r.spawn_token=self.generation_counter
        r.z=.08; r.orientation=[0,0,math.sin(r.yaw/2),math.cos(r.yaw/2)]
        self.robots[r.cfg["name"]]=r
    def remove(self,name): self.robots.pop(name)
    def poses(self): return self._poses
    def reset(self,r):
        self.generation_counter+=1
        r.spawn_token=self.generation_counter
        r.z=.08; r.speed=r.turn=0
    def control(self,dt):
        for r in self.robots.values():
            if r.seeking and not r.undock:
                r.nav_tick=getattr(r,"nav_tick",0)+dt
                if not getattr(r,"nav_path",[]) or r.nav_tick>=2:
                    r.nav_tick=0
                    dock=min(self.layout["docks"],key=lambda d:math.hypot(r.x-d["x"],r.y-d["y"]),default=None)
                    obs=[(pos[0][0],pos[0][1],o["w"],o["d"],o.get("yaw",0)) for o,pos in zip(self.layout["objects"],self._poses) if o["h"]>.045 and (o.get("asset") or o["z"]-o["h"]/2<.20)]
                    obs.extend((other.x,other.y,.36,.36,other.yaw) for other in self.robots.values() if other is not r)
                    r.nav_path=plan((r.x,r.y),(dock["x"],dock["y"]),obs) if dock else []
                while r.nav_path and math.dist((r.x,r.y),r.nav_path[0])<.12:r.nav_path.pop(0)
            else:r.nav_path=[]
            r.control(self.layout["docks"],dt)
    def request(self):
        return {n:dict(config=r.cfg,x=r.x,y=r.y,z=r.z,yaw=r.yaw,spawn=r.spawn_token,left=r.left,right=r.right,tilt=r.tilt,light=r.light,laser=r.laser,brushes=r.brushes) for n,r in self.robots.items()}
    def update(self,state):
        if state.get("generation")!=self.generation:return
        self._poses=state["poses"]
        for n,d in state["rovers"].items():
            r=self.robots.get(n)
            if not r or d["spawn"]!=r.spawn_token:continue
            for k in ("x","y","z","yaw","orientation","speed","turn","proximity","cliffs","cliff_signals","wheel_drops","wheel_current","bump_left","bump_right","ir","virtual_wall","dirt"):
                if k in d:setattr(r,k,d[k])
            r.distance+=d["distance"];r.angle+=d["angle"]
            r.enc_left+=d["enc_left"];r.enc_right+=d["enc_right"]
            r.temperature+=(23+sum(r.wheel_current)*.009-r.temperature)*.001
