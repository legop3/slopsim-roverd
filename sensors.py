"""MRR direct JSON sensor model. Reserved and unsupported hardware fields are omitted."""
import math,time
from copy import deepcopy
def wrap(v): return (round(v)+32768)%65536-32768
def snapshot(r,consume=False):
    left,right=r.speed-r.turn,r.speed+r.turn
    current=getattr(r,"wheel_current",(0,0))
    charging=r.docked and r.battery<100
    code=2 if charging else 4 if r.docked else 0
    mode=1 if r.battery<=0 and not r.docked else 2 if r.docked or r.seeking else 4
    out=dict(
        bumpsAndWheelDrops=dict(bumpLeft=r.bump_left,bumpRight=r.bump_right,**getattr(r,"wheel_drops",{})),
        lightBumper={k:v>500 for k,v in r.proximity.items()},
        **{"lightBump"+k[0].upper()+k[1:]+"Signal":v for k,v in r.proximity.items()},
        **{"cliff"+k:v for k,v in r.cliffs.items()},
        **{"cliff"+k+"Signal":v for k,v in getattr(r,"cliff_signals",{}).items()},
        encoderCountsLeft=wrap(r.enc_left),encoderCountsRight=wrap(r.enc_right),
        distanceMm=round(r.distance,2),angleDeg=round(r.angle,2),
        requestedLeftVelocity=round(r.left),requestedRightVelocity=round(r.right),
        voltageMv=round(11500+r.battery*25),
        currentMa=round(500 if charging else 0 if r.docked else -150-sum(current)),
        batteryTemperatureC=round(getattr(r,"temperature",23),1),
        batteryChargeMah=round(r.battery*30),batteryCapacityMah=3000,
        chargingSources=dict(homeBase=r.docked,internalCharger=False,raw=2 if r.docked else 0),
        chargingState=dict(code=code,label={0:"not charging",2:"full charging",4:"waiting"}[code]),
        oiMode=dict(code=mode,label={1:"off",2:"passive",4:"full"}[mode]),
        wheelLeftCurrentMa=round(current[0]),wheelRightCurrentMa=round(current[1]),
        wheelOvercurrents=dict(leftWheel=current[0]>=850,rightWheel=current[1]>=850,mainBrush=False,sideBrush=False),
        wheelSpeedsMmPerSecond=dict(left=round(left),right=round(right),center=round((left+right)/2)),
        stasis=r.speed>10,
        virtualWall=getattr(r,"virtual_wall",False),dirtDetect=getattr(r,"dirt",0),
        buttons=getattr(r,"buttons",{}),songNumber=getattr(r,"song_number",0),songPlaying=time.monotonic()<getattr(r,"song_until",0),
        mainBrushCurrentMa=round(abs(getattr(r,"brushes",{}).get("main",0))*3),sideBrushCurrentMa=round(abs(getattr(r,"brushes",{}).get("side",0))*2),
        **getattr(r,"ir",{}))
    if "right" in r.proximity:
        out["wallSignal"]=round(r.proximity["right"]*1023/4095)
        out["wall"]=out["wallSignal"]>125
    if consume: r.distance=r.angle=0.
    return out
