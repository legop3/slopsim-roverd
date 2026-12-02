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
# Additional reusable room, workshop and outdoor pieces.
asset("toilet","Bathroom",0,[part(0,0,.19,.33,.48,.38,"#eeeef0","cylinder"),part(0,.18,.49,.36,.21,.52,"#eeeef0"),part(0,-.035,.42,.39,.49,.09,"#ffffff")])
asset("sink","Bathroom",0,[part(0,0,.4,.35,.31,.8,"#e3e5e5"),part(0,0,.83,.65,.47,.12,"#ffffff"),part(0,.16,.98,.035,.035,.19,"#acb6bd")])
asset("bathtub","Bathroom",0,[part(0,0,.12,1.6,.7,.24,"#eeeeee"),part(0,-.32,.36,1.6,.06,.48,"#f9f9f9"),part(0,.32,.36,1.6,.06,.48,"#f9f9f9"),part(-.77,0,.36,.06,.64,.48,"#f9f9f9"),part(.77,0,.36,.06,.64,.48,"#f9f9f9")])
asset("workbench","Workshop",0,[part(0,0,.9,1.6,.65,.1,"#99704c"),part(0,0,.3,1.5,.55,.06,"#777d80")]+[part(x,y,.42,.09,.09,.84,"#53595b") for x in (-.7,.7) for y in (-.25,.25)])
asset("toolbox","Workshop",3,[part(0,0,.15,.48,.29,.3,"#a34232"),part(0,0,.32,.18,.06,.07,"#343638")])
asset("tire","Workshop",5,[part(0,0,.12,.48,.48,.24,"#252629","cylinder")])
asset("pallet","Workshop",8,[part(x,0,.045,.1,.8,.09,"#9b7952") for x in (-.4,0,.4)]+[part(0,y,.11,1,.11,.04,"#b29167") for y in (-.32,-.16,0,.16,.32)])
asset("fence","Outdoor",0,[part(x,0,.55,.08,.08,1.1,"#a48762") for x in (-.95,.95)]+[part(0,0,z,2,.06,.09,"#a48762") for z in (.35,.85)]+[part(x,0,.57,.1,.05,.9,"#bfa17a") for x in [-.8,-.6,-.4,-.2,0,.2,.4,.6,.8]])
asset("patio-table","Outdoor",0,[part(0,0,.72,.85,.85,.06,"#8f999c","cylinder"),part(0,0,.34,.09,.09,.68,"#606a70","cylinder"),part(0,0,.035,.48,.48,.07,"#606a70","cylinder")])
asset("traffic-barrier","Workshop",2,[part(0,0,.4,1,.07,.25,"#e9a641"),part(-.4,0,.2,.06,.4,.4,"#34383a"),part(.4,0,.2,.06,.4,.4,"#34383a")])
for i,c in enumerate(("#eee4cc","#a6b6c5","#9eae94","#d3a5a0","#775d4c","#555c69","#dedede","#c1a46b")):
    asset("storage-bin-"+str(i+1),"Props",.7,[part(0,0,.14,.42,.32,.28,c),part(0,0,.29,.44,.34,.025,"#555b61")])
    asset("floor-tile-"+str(i+1),"Architecture",0,[part(0,0,.006,1,1,.012,c)])
    asset("bollard-"+str(i+1),"Outdoor",0,[part(0,0,.35,.12,.12,.7,c,"cylinder"),part(0,0,.7,.13,.13,.04,"#eee7b3","cylinder")])
asset("virtual-wall","Robotics",0,[part(0,0,.09,.09,.09,.18,"#39424c")])
asset("dirt-patch","Robotics",0,[part(0,0,.002,.75,.75,.004,"#8b765e")])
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
        ("tree",-5.5,7.5,0,0),("tree",5.5,7.5,0,0),("plant",5.8,-1,0,3),("workbench",4,4.5,0,0),("toolbox",4,3.8,0,3),("pallet",5,3.8,0,8),("patio-table",2,6.5,0,0),("fence",-4,9,0,0),("fence",-2,9,0,0),("fence",0,9,0,0),("fence",2,9,0,0),("fence",4,9,0,0)
    ]: objects.append(instance(id,x,y,a,m))
    return dict(floor="#c4ad90",objects=objects,docks=[dict(x=-6.4,y=-.5,yaw=0),dict(x=6.4,y=.5,yaw=math.pi)])
