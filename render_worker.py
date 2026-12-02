"""Dedicated renderer process; owns its own Bullet scene and EGL context."""
import os
from types import SimpleNamespace
import pybullet as p
from sim import World
world=None
revision=None
def render(snapshot,name):
    global world,revision
    rev,layout,poses,rovers=snapshot
    if world is None:
        world=World(layout)
        revision=rev
    elif revision!=rev:
        world.apply_layout(layout)
        revision=rev
    names=set(rovers)
    for n in set(world.robots)-names: world.remove(n)
    for n,d in rovers.items():
        cfg=d["config"]
        r=world.robots.get(n)
        if r is None or r.cfg!=cfg:
            if r is not None: world.remove(n)
            r=SimpleNamespace(cfg=cfg,x=d["x"],y=d["y"],yaw=d["yaw"])
            world.add(r)
        r.x,r.y,r.z,r.yaw,r.tilt,r.light=d["x"],d["y"],d["z"],d["yaw"],d["tilt"],d["light"]
        r.orientation=d["orientation"]
        p.resetBasePositionAndOrientation(r.body,[r.x,r.y,r.z],r.orientation,physicsClientId=world.client)
    for b,(pos,ori) in zip(world.object_bodies,poses):
        p.resetBasePositionAndOrientation(b,pos,ori,physicsClientId=world.client)
    if name=="overview":
        frame=world.render([10,-12,14],[0,0,0],[0,0,1],640,360,55)
    else:
        frame=world.frame(world.robots[name])
    return frame,world.renderer_name
