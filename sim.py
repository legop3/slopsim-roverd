"""Shared headless rigid-body world. Coordinates are metres, yaw is radians."""
import math, os, pkgutil, logging, tempfile, struct, zlib
import pybullet as p
import numpy as np
from assets import CAT, furnished
from navigation import plan

def box(x,y,w,d,h,color,z=None):
    return dict(x=x,y=y,w=w,d=d,h=h,color=color,z=h/2 if z is None else z)

def legacy_house():
    walls=[box(0,-4,12,.15,2.5,"#e0d7c4"),box(0,4,12,.15,2.5,"#e0d7c4"),box(-6,0,.15,8,2.5,"#e0d7c4"),box(6,0,.15,8,2.5,"#e0d7c4"),box(0,-2.5,.15,3,2.5,"#d1c8b7"),box(0,2.7,.15,2.6,2.5,"#d1c8b7"),box(3,0,3.8,.15,2.5,"#d1c8b7")]
    furniture=[box(-4,-2,2,.85,.55,"#527a89"),box(-4,-2.38,2,.18,.95,"#527a89"),box(-3,-.6,1.1,.7,.42,"#98724d"),box(-5,2,1.3,2,.5,"#a7b5d1"),box(-5,2.8,1.3,.4,.68,"#ece9dd"),box(3,-2,1.5,1,.75,"#a17e54"),box(2,-2,.45,.45,.5,"#666b67"),box(4,-2,.45,.45,.5,"#666b67"),box(4,3,2,.65,.9,"#8b9098"),box(5,2,.6,.6,.75,"#536c48")]
    # Detailed furniture, skirting, rugs, cabinet doors and movable clutter.
    extra=[]
    for x in (-5.9,5.9): extra.append(box(x,0,.045,7.8,.11,"#f5f0e5"))
    for y in (-3.9,3.9): extra.append(box(0,y,11.8,.045,.11,"#f5f0e5"))
    extra += [box(-4,-1.95,1.8,.65,.12,"#83a3ab",.61),box(-4,-2.36,1.8,.13,.35,"#83a3ab",.79),box(-5,-1.95,.18,.85,.72,"#527a89"),box(-3,-1.95,.18,.85,.72,"#527a89"),box(-5,2,1.22,1.45,.13,"#e9e6dc",.565),box(-5.3,2.65,.5,.32,.12,"#ffffff",.63),box(-4.7,2.65,.5,.32,.12,"#ffffff",.63)]
    # Open-legged dining table instead of a solid block.
    furniture=[o for o in furniture if not (o["x"]==3 and o["y"]==-2)]
    extra.append(box(3,-2,1.5,1,.09,"#a17e54",.705))
    for x in (2.35,3.65):
        for y in (-2.4,-1.6): extra.append(box(x,y,.09,.09,.66,"#735032"))
    for x in (3.3,3.95,4.6):
        extra.append(box(x,2.66,.58,.035,.65,"#b6c0bd",.43))
        extra.append(box(x,2.63,.22,.04,.035,"#444b4d",.65))
    for x,y in [(-2.4,-2.8),(1,-2.8),(4.8,-1),(-3,2.7)]:
        o=box(x,y,.19,.22,.24,"#bd8950"); o["mass"]=.25; extra.append(o)
    return dict(objects=walls+furniture+extra,docks=[dict(x=-5.5,y=-.4,yaw=0),dict(x=5.5,y=1.2,yaw=math.pi)],floor="#b8a48a")

def house(): return furnished()

def rgba(s):
    return [int(s[i:i+2],16)/255 for i in (1,3,5)]+[1]

def clamp(v,a,b): return max(a,min(b,v))

class World:
    def __init__(self, layout, rendering=True):
        self.client=p.connect(p.DIRECT)
        self.layout=layout
        self.object_bodies=[]
        self.renderer=p.ER_TINY_RENDERER
        self.plugin=-1
        if rendering and os.getenv('SIM_RENDERER','auto')!='tiny':
            try:
                loader=pkgutil.get_loader('eglRenderer')
                if loader: self.plugin=p.loadPlugin(loader.get_filename(),'_eglRendererPlugin',physicsClientId=self.client)
                if self.plugin>=0: self.renderer=p.ER_BULLET_HARDWARE_OPENGL
            except Exception: logging.exception('EGL unavailable; using TinyRenderer')
        logging.info('Renderer: %s',self.renderer_name)
        self.textures={}
        self.robots={}
        self.build()
    @property
    def renderer_name(self): return 'EGL/OpenGL' if self.plugin>=0 else 'TinyRenderer'
    def build(self):
        p.resetSimulation(physicsClientId=self.client)
        self.textures.clear()
        self.object_bodies=[]
        p.setPhysicsEngineParameter(numSolverIterations=50,physicsClientId=self.client)
        p.setGravity(0,0,-9.81,physicsClientId=self.client)
        p.setTimeStep(1/60,physicsClientId=self.client)
        self.make_box(box(0,0,40,40,.1,self.layout["floor"],-.05))
        for o in self.layout["objects"]: self.object_bodies.append(self.make_object(o))
        for d in self.layout["docks"]:
            self.make_box(box(d["x"]-.22*math.cos(d["yaw"]),d["y"]-.22*math.sin(d["yaw"]),.12,.12,.13,"#47b88a"))
        for r in self.robots.values(): self.spawn(r)
    def make_object(self,o):
        if not o.get("asset"): return self.make_box(o)
        c=self.client; parts=CAT[o["asset"]]["parts"]
        types=[{"box":p.GEOM_BOX,"sphere":p.GEOM_SPHERE,"cylinder":p.GEOM_CYLINDER}[v["shape"]] for v in parts]
        half=[[v[k]/2 for k in ("w","d","h")] for v in parts]
        radii=[v["w"]/2 for v in parts]; lengths=[v["h"] for v in parts]
        positions=[[v[k] for k in ("x","y","z")] for v in parts]
        orientations=[p.getQuaternionFromEuler([v["pitch"],0,0]) for v in parts]
        col=p.createCollisionShapeArray(shapeTypes=types,halfExtents=half,radii=radii,lengths=lengths,collisionFramePositions=positions,collisionFrameOrientations=orientations,physicsClientId=c)
        vis=p.createVisualShapeArray(shapeTypes=types,halfExtents=half,radii=radii,lengths=lengths,visualFramePositions=positions,visualFrameOrientations=orientations,rgbaColors=[rgba(v["color"]) for v in parts],physicsClientId=c)
        body=p.createMultiBody(o.get("mass",0),col,vis,[o["x"],o["y"],o["z"]],p.getQuaternionFromEuler([0,0,o.get("yaw",0)]),physicsClientId=c)
        p.changeDynamics(body,-1,lateralFriction=o.get("friction",.6),restitution=o.get("restitution",.2),physicsClientId=c)
        return body
    def apply_layout(self,layout):
        """Retain rover bodies and unchanged objects across editor commits."""
        old=self.layout
        if old["floor"]!=layout["floor"] or old["docks"]!=layout["docks"]:
            self.layout=layout
            self.build()
            return
        # Match exact unchanged objects; only replace changed/removed instances.
        remaining=list(zip(old["objects"],self.object_bodies))
        bodies=[]
        for obj in layout["objects"]:
            match=next((i for i,(o,b) in enumerate(remaining) if o==obj),None)
            if match is None: bodies.append(self.make_object(obj))
            else: bodies.append(remaining.pop(match)[1])
        for _,body in remaining: p.removeBody(body,physicsClientId=self.client)
        self.layout=layout
        self.object_bodies=bodies
    def poses(self):
        return [list(p.getBasePositionAndOrientation(b,physicsClientId=self.client)) for b in self.object_bodies]
    def make_box(self,o):
        c=self.client
        half=[o[k]/2 for k in ("w","d","h")]
        col=p.createCollisionShape(p.GEOM_BOX,halfExtents=half,physicsClientId=c)
        vis=p.createVisualShape(p.GEOM_BOX,halfExtents=half,rgbaColor=rgba(o["color"]),physicsClientId=c)
        body=p.createMultiBody(o.get("mass",0),col,vis,[o["x"],o["y"],o["z"]],p.getQuaternionFromEuler([0,0,o.get("yaw",0)]),physicsClientId=c)
        p.changeDynamics(body,-1,lateralFriction=o.get("friction",.65),restitution=o.get("restitution",.08),physicsClientId=c)
        if o["w"]==40 and o["d"]==40:
            # Procedural wood-grain texture; no external assets.
            size=256
            yy,xx=np.indices((size,size))
            grain=5*np.sin(xx*.6+2*np.sin(yy*.045))+4*np.sin(xx*1.7)
            seam=np.where((xx%64)<2,-35,0)+np.where(((yy+(xx//64)*71)%128)<2,-25,0)
            rgb=np.clip(np.array([184,164,138])[None,None,:]+(grain+seam)[:,:,None],0,255).astype(np.uint8)
            def chunk(tag,data): return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
            png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",size,size,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(b"\0"+row.tobytes() for row in rgb)))+chunk(b"IEND",b"")
            with tempfile.NamedTemporaryFile(suffix=".png") as temp:
                temp.write(png); temp.flush()
                tex=p.loadTexture(temp.name,physicsClientId=c)
            p.changeVisualShape(body,-1,textureUniqueId=tex,physicsClientId=c)
        return body
    def spawn(self,r):
        if r.cfg.get("physicalWheels",False):
            self.spawn_wheeled(r)
            return
        c=self.client
        col=p.createCollisionShape(p.GEOM_CYLINDER,radius=.18,height=.15,physicsClientId=c)
        vis=p.createVisualShape(p.GEOM_CYLINDER,radius=.18,length=.15,rgbaColor=rgba(r.cfg["color"]),physicsClientId=c)
        front=p.createVisualShape(p.GEOM_BOX,halfExtents=[.035,.075,.035],rgbaColor=[.08,.09,.1,1],physicsClientId=c)
        r.body=p.createMultiBody(baseMass=2,baseCollisionShapeIndex=col,baseVisualShapeIndex=vis,basePosition=[r.x,r.y,.08],baseOrientation=p.getQuaternionFromEuler([0,0,r.yaw]),linkMasses=[0],linkCollisionShapeIndices=[-1],linkVisualShapeIndices=[front],linkPositions=[[.16,0,.055]],linkOrientations=[[0,0,0,1]],linkInertialFramePositions=[[0,0,0]],linkInertialFrameOrientations=[[0,0,0,1]],linkParentIndices=[0],linkJointTypes=[p.JOINT_FIXED],linkJointAxis=[[0,0,1]],physicsClientId=c)
        p.changeDynamics(r.body,-1,lateralFriction=.12,linearDamping=.15,angularDamping=.15,restitution=.05,physicsClientId=c)
        r.orientation=p.getQuaternionFromEuler([0,0,r.yaw]); r.z=.08
        r.proximity={}; r.cliffs={}; r.bump_left=r.bump_right=False
        r.enc_left=r.enc_right=0.; r.distance=r.angle=0.; r.sensor_tick=0
        r.cliff_signals={}; r.wheel_drops={}; r.ir={}; r.wheel_current=(0,0)
        r.temperature=getattr(r,"temperature",23.)
    def spawn_wheeled(self,r):
        c=self.client
        chassis=p.createCollisionShape(p.GEOM_CYLINDER,radius=.15,height=.08,physicsClientId=c)
        visual=p.createVisualShape(p.GEOM_CYLINDER,radius=.15,length=.08,rgbaColor=rgba(r.cfg["color"]),physicsClientId=c)
        q=p.getQuaternionFromEuler([math.pi/2,0,0])
        wheel=p.createCollisionShape(p.GEOM_CYLINDER,radius=.036,height=.025,collisionFrameOrientation=q,physicsClientId=c)
        wvis=p.createVisualShape(p.GEOM_CYLINDER,radius=.036,length=.025,visualFrameOrientation=q,rgbaColor=[.08,.08,.08,1],physicsClientId=c)
        caster=p.createCollisionShape(p.GEOM_SPHERE,radius=.025,physicsClientId=c)
        cv=p.createVisualShape(p.GEOM_SPHERE,radius=.025,rgbaColor=[.25,.25,.25,1],physicsClientId=c)
        r.body=p.createMultiBody(baseMass=2,baseCollisionShapeIndex=chassis,baseVisualShapeIndex=visual,basePosition=[r.x,r.y,.085],baseOrientation=p.getQuaternionFromEuler([0,0,r.yaw]),linkMasses=[.08,.08,.02,.02],linkCollisionShapeIndices=[wheel,wheel,caster,caster],linkVisualShapeIndices=[wvis,wvis,cv,cv],linkPositions=[[0,.14,-.049],[0,-.14,-.049],[.11,0,-.06],[-.11,0,-.06]],linkOrientations=[[0,0,0,1]]*4,linkInertialFramePositions=[[0,0,0]]*4,linkInertialFrameOrientations=[[0,0,0,1]]*4,linkParentIndices=[0]*4,linkJointTypes=[p.JOINT_REVOLUTE,p.JOINT_REVOLUTE,p.JOINT_FIXED,p.JOINT_FIXED],linkJointAxis=[[0,1,0],[0,1,0],[0,0,1],[0,0,1]],physicsClientId=c)
        for j in (0,1): p.changeDynamics(r.body,j,lateralFriction=1.2,rollingFriction=.001,physicsClientId=c)
        for j in (2,3): p.changeDynamics(r.body,j,lateralFriction=.015,physicsClientId=c)
        r.orientation=p.getQuaternionFromEuler([0,0,r.yaw]); r.z=.085
        r.proximity={}; r.cliffs={}; r.bump_left=r.bump_right=False
        r.enc_left=r.enc_right=0.; r.distance=r.angle=0.; r.sensor_tick=0
        r.cliff_signals={}; r.wheel_drops={}; r.ir={}; r.wheel_current=(0,0)
        r.temperature=getattr(r,"temperature",23.)
    def add(self,r):
        self.robots[r.cfg["name"]]=r
        self.spawn(r)
    def remove(self,name):
        r=self.robots.pop(name)
        p.removeBody(r.body,physicsClientId=self.client)
    def step(self):
        c=self.client
        for r in self.robots.values():
            if r.seeking and not r.undock:
                r.nav_tick=getattr(r,"nav_tick",0)+1
                if r.nav_tick%120==1 or not hasattr(r,"nav_path"):
                    docks=self.layout["docks"]
                    if docks:
                        dock=min(docks,key=lambda d:math.hypot(r.x-d["x"],r.y-d["y"]))
                        obs=[]
                        for o,(pos,ori) in zip(self.layout["objects"],self.poses()):
                            if o["h"]<.045: continue
                            if not o.get("asset") and pos[2]-o["h"]/2>.20: continue
                            obs.append((pos[0],pos[1],o["w"],o["d"],p.getEulerFromQuaternion(ori)[2]))
                        for other in self.robots.values():
                            if other is not r: obs.append((other.x,other.y,.36,.36,other.yaw))
                        r.nav_path=plan((r.x,r.y),(dock["x"],dock["y"]),obs)
                    else: r.nav_path=[]
                while r.nav_path and math.dist((r.x,r.y),r.nav_path[0])<.12: r.nav_path.pop(0)
            else: r.nav_tick=0; r.nav_path=[]
            r.control(self.layout["docks"])
            if r.cfg.get("physicalWheels",False):
                for j,speed in enumerate((r.left,r.right)):
                    p.setJointMotorControl2(r.body,j,p.VELOCITY_CONTROL,targetVelocity=speed/36,force=.35,physicsClientId=c)
                continue
            v=(r.left+r.right)/2000
            omega=(r.right-r.left)/1000/.28
            vel,ang=p.getBaseVelocity(r.body,physicsClientId=c)
            # Closed-loop traction forces, not teleportation or imposed velocity.
            fx=clamp((v*math.cos(r.yaw)-vel[0])*22,-12,12)
            fy=clamp((v*math.sin(r.yaw)-vel[1])*22,-12,12)
            p.applyExternalForce(r.body,-1,[fx,fy,0],list(p.getBasePositionAndOrientation(r.body,physicsClientId=c)[0]),p.WORLD_FRAME,physicsClientId=c)
            # Apply force at the centre of mass to avoid artificial pitch.
            # WORLD_FRAME force application position is absolute.
            p.applyExternalTorque(r.body,-1,[0,0,clamp((omega-ang[2])*.65,-.8,.8)],p.WORLD_FRAME,physicsClientId=c)
        p.stepSimulation(physicsClientId=c)
        for r in self.robots.values():
            pos,ori=p.getBasePositionAndOrientation(r.body,physicsClientId=c)
            r.x,r.y=pos[:2]
            r.yaw=p.getEulerFromQuaternion(ori)[2]
            r.orientation=ori; r.z=pos[2]
            vel,ang=p.getBaseVelocity(r.body,physicsClientId=c)
            r.speed=(vel[0]*math.cos(r.yaw)+vel[1]*math.sin(r.yaw))*1000
            r.turn=ang[2]*140
            r.bump_left=r.bump_right=False
            for k in p.getContactPoints(bodyA=r.body,physicsClientId=c):
                if abs(k[7][2])>.65: continue
                dx,dy=k[5][0]-r.x,k[5][1]-r.y
                if dx*math.cos(r.yaw)+dy*math.sin(r.yaw)<-.04: continue
                side=-dx*math.sin(r.yaw)+dy*math.cos(r.yaw)
                r.bump_left |= side>=-.035
                r.bump_right |= side<=.035
            r.bump=r.bump_left or r.bump_right
            # Motor load is estimated from commanded versus measured speed.
            def motor(target,actual):
                return min(1200,abs(target)*.45+abs(target-actual)*3) if abs(target)>1 else 0
            r.wheel_current=(motor(r.left,r.speed-r.turn),motor(r.right,r.speed+r.turn))
            r.temperature+=(23+sum(r.wheel_current)*.009-r.temperature)/3600
            r.distance+=r.speed/60; r.angle+=math.degrees(ang[2])/60
            if r.cfg.get("physicalWheels",False):
                joints=p.getJointStates(r.body,[0,1],physicsClientId=c)
                r.enc_left=joints[0][0]*508.8/math.tau; r.enc_right=joints[1][0]*508.8/math.tau
                r.wheel_current=tuple(abs(j[3])/.35*1000 for j in joints)
            else:
                r.enc_left+=(r.speed-r.turn)/60*508.8/(math.pi*72)
                r.enc_right+=(r.speed+r.turn)/60*508.8/(math.pi*72)
            r.sensor_tick+=1
            if r.sensor_tick%3==0: self.sense(r,pos[2])
    def sense(self,r,z):
        starts=[]; ends=[]
        keys=["left","frontLeft","centerLeft","centerRight","frontRight","right"]
        for deg in (75,45,15,-15,-45,-75):
            a=r.yaw+math.radians(deg); dx,dy=math.cos(a),math.sin(a)
            starts.append([r.x+.185*dx,r.y+.185*dy,z])
            ends.append([r.x+.8*dx,r.y+.8*dy,z])
        for deg in (95,35,-35,-95):
            a=r.yaw+math.radians(deg); x=r.x+.185*math.cos(a); y=r.y+.185*math.sin(a)
            starts.append([x,y,z+.02]); ends.append([x,y,z-.24])
        # Additional downward rays at the two wheel contact positions.
        for side in (1,-1):
            x=r.x-side*.14*math.sin(r.yaw); y=r.y+side*.14*math.cos(r.yaw)
            starts.append([x,y,z-.076]); ends.append([x,y,z-.24])
        hits=p.rayTestBatch(starts,ends,physicsClientId=self.client)
        r.proximity={k:round(4095*(1-h[2])**2) if h[0]>=0 else 0 for k,h in zip(keys,hits[:6])}
        r.cliffs={k:h[0]<0 or h[2]>.7 for k,h in zip(("Left","FrontLeft","FrontRight","Right"),hits[6:10])}
        r.cliff_signals={k:round(4095*(1-h[2])**2) if h[0]>=0 and h[0]!=r.body else 0 for k,h in zip(("Left","FrontLeft","FrontRight","Right"),hits[6:10])}
        r.wheel_drops={k:h[0]<0 or h[0]==r.body or h[2]>.45 for k,h in zip(("wheelDropLeft","wheelDropRight"),hits[10:])}
        # Dock IR: directional beacon geometry, with line-of-sight occlusion.
        r.ir={"infraredCharacterOmni":0,"infraredCharacterLeft":0,"infraredCharacterRight":0}
        for d in sorted(self.layout["docks"],key=lambda d:math.hypot(r.x-d["x"],r.y-d["y"])):
            dx,dy=r.x-d["x"],r.y-d["y"]; dist=math.hypot(dx,dy)
            if dist>2: continue
            a=d["yaw"]; front=dx*math.cos(a)+dy*math.sin(a); side=-dx*math.sin(a)+dy*math.cos(a)
            if dist>.45 and (front<0 or abs(side)>front*.7): continue
            if dist>.45:
                ux,uy=dx/dist,dy/dist
                hit=p.rayTest([r.x-.19*ux,r.y-.19*uy,z],[d["x"],d["y"],z],physicsClientId=self.client)[0]
                if hit[0]>=0 and hit[2]<.95: continue
            force=dist<.45
            green=front>=0 and side>=-.12; red=front>=0 and side<=.12
            code=(160+int(force)+4*int(green)+8*int(red)) if force or green or red else 0
            r.ir["infraredCharacterOmni"]=code
            bearing=math.atan2(-dy,-dx)-r.yaw; bearing=math.atan2(math.sin(bearing),math.cos(bearing))
            if abs(bearing)<1.5:
                if bearing>=-.3:r.ir["infraredCharacterLeft"]=code
                if bearing<=.3:r.ir["infraredCharacterRight"]=code
            break
        # Floor-local interaction zones use native MRR sensor semantics.
        r.virtual_wall=False; r.dirt=0
        for o in self.layout["objects"]:
            if o.get("asset")=="virtual-wall":
                a=o.get("yaw",0); dx=r.x-o["x"]; dy=r.y-o["y"]
                along=dx*math.cos(a)+dy*math.sin(a); lateral=-dx*math.sin(a)+dy*math.cos(a)
                if 0<along<3 and abs(lateral)<.17: r.virtual_wall=True
            elif o.get("asset")=="dirt-patch" and math.dist((r.x,r.y),(o["x"],o["y"]))<.45:
                r.dirt=max(r.dirt,round(o.get("dirt",255)))
                if any(getattr(r,"brushes",{}).values()):
                    o["dirt"]=max(0,o.get("dirt",255)-2)
        if r.virtual_wall: r.ir["infraredCharacterOmni"]=162
        r.z=z
    def frame(self,r):
        w,h=r.cfg["width"],r.cfg["height"]
        t=math.radians(r.tilt)
        rot=np.asarray(p.getMatrixFromQuaternion(r.orientation)).reshape(3,3)
        eye=np.array([r.x,r.y,r.z])+rot@np.array([.19,0,.11])
        target=eye+rot@np.array([math.cos(t),0,math.sin(t)])
        up=rot@np.array([-math.sin(t),0,math.cos(t)])
        return self.render(eye.tolist(),target.tolist(),up.tolist(),w,h,r.cfg["fov"],r.light)
    def render(self,eye,target,up,w,h,fov,light=False):
        view=p.computeViewMatrix(eye,target,up)
        proj=p.computeProjectionMatrixFOV(fov,w/h,.025,50)
        _,_,pixels,_,_=p.getCameraImage(w,h,view,proj,renderer=self.renderer,lightDirection=[1,1,3],lightAmbientCoeff=.75 if light else .15+.45*self.layout.get("daylight",1),lightDiffuseCoeff=.2+.55*self.layout.get("daylight",1),shadow=int(self.plugin>=0),flags=p.ER_NO_SEGMENTATION_MASK,physicsClientId=self.client)
        return np.asarray(pixels,dtype=np.uint8).reshape(h,w,4)[:,:,:3].copy()
