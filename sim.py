"""Shared headless rigid-body world. Coordinates are metres, yaw is radians."""
import math
import pybullet as p
import numpy as np

def box(x,y,w,d,h,color,z=None):
    return dict(x=x,y=y,w=w,d=d,h=h,color=color,z=h/2 if z is None else z)

def house():
    walls=[box(0,-4,12,.15,2.5,"#e0d7c4"),box(0,4,12,.15,2.5,"#e0d7c4"),box(-6,0,.15,8,2.5,"#e0d7c4"),box(6,0,.15,8,2.5,"#e0d7c4"),box(0,-2.5,.15,3,2.5,"#d1c8b7"),box(0,2.7,.15,2.6,2.5,"#d1c8b7"),box(3,0,3.8,.15,2.5,"#d1c8b7")]
    furniture=[box(-4,-2,2,.85,.55,"#527a89"),box(-4,-2.38,2,.18,.95,"#527a89"),box(-3,-.6,1.1,.7,.42,"#98724d"),box(-5,2,1.3,2,.5,"#a7b5d1"),box(-5,2.8,1.3,.4,.68,"#ece9dd"),box(3,-2,1.5,1,.75,"#a17e54"),box(2,-2,.45,.45,.5,"#666b67"),box(4,-2,.45,.45,.5,"#666b67"),box(4,3,2,.65,.9,"#8b9098"),box(5,2,.6,.6,.75,"#536c48")]
    return dict(objects=walls+furniture,docks=[dict(x=-5.5,y=-.4,yaw=0),dict(x=5.5,y=1.2,yaw=math.pi)],floor="#b8a48a")

def rgba(s):
    return [int(s[i:i+2],16)/255 for i in (1,3,5)]+[1]

def clamp(v,a,b): return max(a,min(b,v))

class World:
    def __init__(self, layout):
        self.client=p.connect(p.DIRECT)
        self.layout=layout
        self.robots={}
        self.build()
    def build(self):
        p.resetSimulation(physicsClientId=self.client)
        p.setGravity(0,0,-9.81,physicsClientId=self.client)
        p.setTimeStep(1/60,physicsClientId=self.client)
        self.make_box(box(0,0,40,40,.1,self.layout["floor"],-.05))
        for o in self.layout["objects"]: self.make_box(o)
        for d in self.layout["docks"]:
            self.make_box(box(d["x"]-.22*math.cos(d["yaw"]),d["y"]-.22*math.sin(d["yaw"]),.12,.12,.13,"#47b88a"))
        for r in self.robots.values(): self.spawn(r)
    def make_box(self,o):
        c=self.client
        half=[o[k]/2 for k in ("w","d","h")]
        col=p.createCollisionShape(p.GEOM_BOX,halfExtents=half,physicsClientId=c)
        vis=p.createVisualShape(p.GEOM_BOX,halfExtents=half,rgbaColor=rgba(o["color"]),physicsClientId=c)
        return p.createMultiBody(0,col,vis,[o["x"],o["y"],o["z"]],physicsClientId=c)
    def spawn(self,r):
        c=self.client
        col=p.createCollisionShape(p.GEOM_CYLINDER,radius=.18,height=.15,physicsClientId=c)
        vis=p.createVisualShape(p.GEOM_CYLINDER,radius=.18,length=.15,rgbaColor=rgba(r.cfg["color"]),physicsClientId=c)
        front=p.createVisualShape(p.GEOM_BOX,halfExtents=[.035,.075,.035],rgbaColor=[.08,.09,.1,1],physicsClientId=c)
        r.body=p.createMultiBody(baseMass=2,baseCollisionShapeIndex=col,baseVisualShapeIndex=vis,basePosition=[r.x,r.y,.08],baseOrientation=p.getQuaternionFromEuler([0,0,r.yaw]),linkMasses=[0],linkCollisionShapeIndices=[-1],linkVisualShapeIndices=[front],linkPositions=[[.16,0,.055]],linkOrientations=[[0,0,0,1]],linkInertialFramePositions=[[0,0,0]],linkInertialFrameOrientations=[[0,0,0,1]],linkParentIndices=[0],linkJointTypes=[p.JOINT_FIXED],linkJointAxis=[[0,0,1]],physicsClientId=c)
        p.changeDynamics(r.body,-1,lateralFriction=.3,linearDamping=0,angularDamping=0,physicsClientId=c)
    def add(self,r):
        self.robots[r.cfg["name"]]=r
        self.spawn(r)
    def remove(self,name):
        r=self.robots.pop(name)
        p.removeBody(r.body,physicsClientId=self.client)
    def step(self):
        c=self.client
        for r in self.robots.values():
            r.control(self.layout["docks"])
            v=(r.left+r.right)/2000
            omega=(r.right-r.left)/1000/.28
            p.resetBaseVelocity(r.body,[v*math.cos(r.yaw),v*math.sin(r.yaw),0],[0,0,omega],physicsClientId=c)
        p.stepSimulation(physicsClientId=c)
        for r in self.robots.values():
            pos,ori=p.getBasePositionAndOrientation(r.body,physicsClientId=c)
            r.x,r.y=pos[:2]
            r.yaw=p.getEulerFromQuaternion(ori)[2]
            vel,ang=p.getBaseVelocity(r.body,physicsClientId=c)
            r.speed=(vel[0]*math.cos(r.yaw)+vel[1]*math.sin(r.yaw))*1000
            r.turn=ang[2]*140
            r.bump=any(abs(k[7][2])<.6 for k in p.getContactPoints(bodyA=r.body,physicsClientId=c))
            p.resetBasePositionAndOrientation(r.body,[r.x,r.y,.08],p.getQuaternionFromEuler([0,0,r.yaw]),physicsClientId=c)
    def frame(self,r):
        w,h=r.cfg["width"],r.cfg["height"]
        a=r.yaw; t=math.radians(r.tilt)
        eye=[r.x+.19*math.cos(a),r.y+.19*math.sin(a),.19]
        target=[eye[0]+math.cos(a)*math.cos(t),eye[1]+math.sin(a)*math.cos(t),eye[2]+math.sin(t)]
        return self.render(eye,target,[0,0,1],w,h,r.cfg["fov"],r.light)
    def render(self,eye,target,up,w,h,fov,light=False):
        view=p.computeViewMatrix(eye,target,up)
        proj=p.computeProjectionMatrixFOV(fov,w/h,.025,50)
        _,_,pixels,_,_=p.getCameraImage(w,h,view,proj,renderer=p.ER_TINY_RENDERER,lightDirection=[1,1,3],lightAmbientCoeff=.75 if light else .45,lightDiffuseCoeff=.75,shadow=1,physicsClientId=self.client)
        return np.asarray(pixels,dtype=np.uint8).reshape(h,w,4)[:,:,:3].copy()
