"""Original procedural compound assets. Z-up, dimensions in metres."""
import math
def part(x,y,z,w,d,h,color,shape="box",pitch=0):
    return dict(x=x,y=y,z=z,w=w,d=d,h=h,color=color,shape=shape,pitch=pitch)
CAT={}
def asset(id,category,mass,parts):
    CAT[id]=dict(category=category,mass=mass,parts=parts)
for name,c in [("oak","#9d7049"),("walnut","#67452f"),("white","#dfded5"),("black","#373b40")]:
    asset("table-"+name,"Furniture",12,[part(0,0,.73,1.4,.85,.07,c)]+[part(x,y,.35,.075,.075,.7,c) for x in (-.61,.61) for y in (-.34,.34)])
    asset("chair-"+name,"Furniture",4,[part(0,0,.45,.44,.44,.07,c),part(0,.19,.72,.44,.07,.49,c)]+[part(x,y,.21,.045,.045,.42,c) for x in (-.18,.18) for y in (-.18,.18)])
    asset("shelf-"+name,"Furniture",18,[part(x,0,.85,.06,.36,1.7,c) for x in (-.48,.48)]+[part(0,0,z,1,.36,.055,c) for z in (.05,.45,.85,1.25,1.68)])
for name,c in [("blue","#527d9b"),("cream","#c7b9a0"),("green","#617967"),("red","#a34e43")]:
    asset("sofa-"+name,"Furniture",45,[part(0,0,.25,2.1,.82,.4,c),part(0,.34,.66,2.1,.18,.58,c)]+[part(x,0,.49,.62,.7,.14,c) for x in (-.65,0,.65)]+[part(x,0,.56,.16,.82,.47,c) for x in (-.99,.99)])
    asset("ball-"+name,"Props",.18,[part(0,0,.12,.24,.24,.24,c,"sphere")])
    asset("crate-"+name,"Props",2,[part(0,0,.18,.42,.35,.36,c)])
    asset("rug-"+name,"Decor",0,[part(0,0,.009,2,1.3,.018,c)])
asset("bed","Furniture",35,[part(0,0,.23,1.55,2.05,.36,"#776652"),part(0,0,.48,1.5,2,.2,"#e3e2db"),part(0,.96,.74,1.55,.13,.72,"#776652"),part(-.36,.64,.64,.62,.38,.12,"#ffffff"),part(.36,.64,.64,.62,.38,.12,"#ffffff"),part(0,-.35,.6,1.5,1.2,.05,"#69829d")])
asset("fridge","Appliances",65,[part(0,0,.91,.72,.7,1.82,"#ccd1d4"),part(0,-.365,1.16,.7,.035,1.22,"#e5e7e8"),part(0,-.365,.31,.7,.035,.54,"#e5e7e8"),part(.26,-.4,1.12,.035,.06,.36,"#626b73")])
asset("counter","Appliances",45,[part(0,0,.43,1.2,.62,.86,"#b4b9aa"),part(0,0,.89,1.23,.65,.06,"#575c60")]+[part(x,-.325,.49,.55,.025,.66,"#d2d6ca") for x in (-.3,.3)]+[part(x,-.35,.73,.22,.045,.028,"#5c6265") for x in (-.3,.3)])
asset("washer","Appliances",55,[part(0,0,.43,.62,.65,.86,"#e6e8e8"),part(0,-.34,.39,.38,.38,.065,"#334453","cylinder",math.pi/2),part(0,-.34,.76,.55,.03,.12,"#929da5")])
asset("television","Appliances",8,[part(0,0,.035,.65,.3,.07,"#282b2e"),part(0,0,.18,.08,.08,.25,"#282b2e"),part(0,0,.46,1.03,.075,.61,"#20272e")])
asset("plant","Decor",3,[part(0,0,.15,.28,.28,.3,"#ad7356","cylinder"),part(0,0,.43,.06,.06,.5,"#655a36","cylinder")]+[part(x,y,z,.32,.3,.28,"#547d49","sphere") for x,y,z in [(.1,0,.58),(-.1,.05,.65),(0,-.1,.73),(0,.1,.54)]])
asset("tree","Outdoor",0,[part(0,0,1.3,.28,.28,2.6,"#765739","cylinder")]+[part(x,y,z,1.8,1.8,1.7,"#52734a","sphere") for x,y,z in [(0,0,2.7),(.65,0,2.3),(-.5,.3,2.4)]])
asset("bench","Outdoor",15,[part(0,0,.45,1.45,.46,.09,"#a27d52"),part(0,.21,.7,1.45,.07,.45,"#a27d52")]+[part(x,y,.2,.08,.08,.4,"#42484b") for x in (-.6,.6) for y in (-.16,.16)])
asset("ramp","Architecture",0,[part(0,0,.18,1.2,.8,.1,"#969da2","box",.25)])
asset("wall","Architecture",0,[part(0,0,1.25,2,.14,2.5,"#dfd9cb")])
asset("door","Architecture",0,[part(0,0,1,.85,.055,2,"#ad8562"),part(.32,-.055,1,.08,.07,.045,"#c5a45a")])
asset("window","Architecture",0,[part(0,0,1.5,1.2,.07,.9,"#9bc2d3"),part(0,0,1.5,.04,.09,.95,"#e8e8df"),part(0,0,1.5,1.23,.09,.04,"#e8e8df")])
asset("box","Props",.35,[part(0,0,.16,.4,.32,.32,"#b28a54"),part(0,0,.322,.06,.32,.004,"#e0bd85")])
asset("cone","Props",.4,[part(0,0,.025,.32,.32,.05,"#34383b"),part(0,0,.18,.2,.2,.3,"#f28b29","cylinder")])
def instance(id,x,y,yaw=0,mass=None):
    a=CAT[id]; parts=a["parts"]
    return dict(asset=id,name=id,x=x,y=y,z=0,w=max(abs(p["x"])*2+p["w"] for p in parts),d=max(abs(p["y"])*2+p["d"] for p in parts),h=max(p["z"]+p["h"]/2 for p in parts),yaw=yaw,color=parts[0]["color"],mass=a["mass"] if mass is None else mass)
def furnished():
    from sim import box
    objects=[]
    def wall(x,y,w,d,h=2.5,z=None):
        o=box(x,y,w,d,h,"#e3ded0",z); o["name"]="Wall"; objects.append(o)
    # Four rooms around a wide open hallway, plus exterior patio.
    for y in (-5,5): wall(0,y,14,.16)
    for x in (-7,7): wall(x,0,.16,10)
    for y in (-3.5,3.5): wall(-1,y,.14,3)
    for x in (-4.9,4.9): wall(x,0,4.2,.14)
    for x in (-6.9,6.9): objects.append(box(x,0,.05,9.7,.12,"#f7f4ee"))
    for id,x,y,a,m in [
        ("sofa-blue",-5,-3,0,0),("table-oak",-4,-1.7,0,0),("rug-cream",-4,-2,0,0),
        ("shelf-white",-6.65,-2,math.pi/2,0),("plant",-2,-4.5,0,3),
        ("bed",-5,3.2,0,0),("shelf-walnut",-6.5,1.5,math.pi/2,0),("rug-green",-3.8,2.8,0,0),
        ("counter",3,-4.55,0,0),("counter",4.25,-4.55,0,0),("fridge",5.4,-4.55,0,0),
        ("table-walnut",3,-2.1,0,0),("chair-oak",3,-1.4,math.pi,4),("chair-oak",3,-2.85,0,4),
        ("washer",6.4,3.8,math.pi/2,0),("shelf-black",6.4,1.7,math.pi/2,0),("box",4,3,0,.35),
        ("crate-blue",5,2,0,2),("ball-red",1.8,1.8,0,.18),("bench",0,6.3,0,0),
        ("tree",-5.5,7.5,0,0),("tree",5.5,7.5,0,0),("plant",5.8,-1,0,3)
    ]: objects.append(instance(id,x,y,a,m))
    return dict(floor="#c4ad90",objects=objects,docks=[dict(x=-6.4,y=-.5,yaw=0),dict(x=6.4,y=.5,yaw=math.pi)])
