import sys, unittest
sys.path.insert(0,"/app")
from server import Rover, validate
from sim import World, house
class Tests(unittest.TestCase):
    def test_shared_world(self):
        w=World(house())
        a=Rover(dict(name="a",width=320,height=180),[-2,0,0]); b=Rover(dict(name="b"),[-1,0,0])
        w.add(a); w.add(b)
        a.command(dict(type="drive",driveDirect=dict(left=300,right=300)))
        for _ in range(300): w.step()
        self.assertGreater(a.x,-2)
        self.assertLess(a.x,b.x)
        self.assertEqual(len(a.proximity),6)
        self.assertEqual(len(a.cliffs),4)
        self.assertGreater(a.enc_left,0)
        self.assertEqual(len(w.poses()),len(w.layout["objects"]))
    def test_compound_assets(self):
        from assets import CAT, instance
        self.assertGreater(len(CAT),30)
        w=World(dict(floor="#aaaaaa",objects=[instance("chair-oak",0,0),instance("ball-red",1,0)],docks=[]),rendering=False)
        self.assertEqual(len(w.poses()),2)
    def test_navigation(self):
        from navigation import plan
        path=plan((-2,0),(2,0),[(0,0,.5,2,0)])
        self.assertTrue(path)
        self.assertTrue(any(abs(y)>1 for x,y in path))
    def test_mrr_sensor_snapshot(self):
        from sensors import snapshot
        r=Rover(dict(name="sensor-test"))
        r.distance=12.5; r.angle=3
        r.cliffs={"Left":False}; r.cliff_signals={"Left":900}
        r.proximity={"right":1024}; r.wheel_current=(900,100)
        s=snapshot(r)
        self.assertEqual(s["distanceMm"],12.5)
        self.assertEqual(s["cliffLeftSignal"],900)
        self.assertTrue(s["wheelOvercurrents"]["leftWheel"])
        self.assertNotIn("lidar",s)
        self.assertNotIn("imu",s)
        self.assertEqual(s["dirtDetect"],0)
        self.assertEqual(r.distance,12.5)
        r.sensors()
        self.assertEqual(r.distance,0)
    def test_controls(self):
        from sensors import snapshot
        r=Rover(dict(name="control"))
        r.command(dict(type="motors",motorPwm=dict(main=100,side=50,vacuum=0)))
        self.assertEqual(snapshot(r)["mainBrushCurrentMa"],300)
        r.command(dict(type="laser",laser=dict(action="on")))
        self.assertTrue(r.state()["state"]["laserOn"])
    def test_incremental_layout(self):
        from copy import deepcopy
        from assets import instance
        w=World(dict(floor="#aaaaaa",objects=[instance("chair-oak",0,0)],docks=[]),rendering=False)
        r=Rover(dict(name="retained"));w.add(r)
        body=r.body; obj=w.object_bodies[0]
        layout=deepcopy(w.layout);layout["objects"].append(instance("ball-red",1,0))
        w.apply_layout(layout)
        self.assertEqual(r.body,body)
        self.assertEqual(w.object_bodies[0],obj)
        self.assertEqual(len(w.object_bodies),2)
    def test_spatial_audio(self):
        import numpy as np
        from audio import mix,SAMPLES
        a=Rover(dict(name="speaker"),[0,0,0])
        b=Rover(dict(name="listener"),[1,0,0])
        a.audio_frame=np.full(SAMPLES,1000,dtype=np.int16);a.audio_time=10
        self.assertEqual(np.frombuffer(mix(b,[a,b],10),dtype="<i2")[0],250)
        self.assertEqual(np.frombuffer(mix(b,[a,b],11),dtype="<i2")[0],0)
        self.assertEqual(np.frombuffer(mix(a,[a],10),dtype="<i2")[0],0)
    def test_protocol(self):
        r=Rover(dict(name="test"))
        self.assertEqual(r.hello()["type"],"hello")
        self.assertEqual(r.state()["state"]["battery"]["percent"],100)
        r.command(dict(type="headlight",headlight=dict(action="on")))
        self.assertTrue(r.state()["state"]["headlightOn"])
        with self.assertRaises(ValueError): r.command(dict(type="raw"))
    def test_config(self):
        with self.assertRaises(ValueError): validate(dict(name="../bad"))
        with self.assertRaises(ValueError): validate(dict(width=321))
