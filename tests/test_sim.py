import sys, unittest, math
sys.path.insert(0,"/app")
from server import Rover,validate
from sim import World,house
from sensors import snapshot
class Tests(unittest.TestCase):
    def test_registry(self):
        w=World(house());r=Rover(dict(name="a"));w.add(r)
        self.assertEqual(w.request()["a"]["spawn"],1)
        w.reset(r);self.assertEqual(w.request()["a"]["spawn"],2)
        self.assertEqual(len(w.poses()),len(w.layout["objects"]))
    def test_first_and_repeated_telemetry(self):
        w=World(dict(floor="#aaaaaa",objects=[],docks=[]))
        r=Rover(dict(name="test"));w.add(r)
        r.command(dict(type="drive",driveDirect=dict(left=200,right=200)))
        packet=dict(generation=w.generation,poses=[],rovers={"test":dict(spawn=r.spawn_token,x=0,y=0,z=.08,yaw=0,orientation=[0,0,0,1],speed=200,turn=0,wheel_current=[90,90],distance=5,angle=0,enc_left=10,enc_right=10)})
        for _ in range(100):
            w.control(.025)
            w.update(packet)
            self.assertEqual(r.left,200)
            self.assertEqual(r.right,200)
        self.assertGreater(r.temperature,23)
        self.assertEqual(r.distance,500)
        self.assertEqual(r.enc_left,1000)
        self.assertEqual(snapshot(r)["wheelLeftCurrentMa"],90)
    def test_audible_motor_and_speaker(self):
        import numpy as np
        from audio import mix,SAMPLES
        r=Rover(dict(name="a"))
        r.left=r.right=200
        pcm=np.frombuffer(mix(r,[r],10,include_self=True),dtype="<i2")
        self.assertGreater(np.max(np.abs(pcm)),100)
        r.stop();r.audio_time=10;r.audio_frame=np.full(SAMPLES,1000,dtype=np.int16)
        self.assertEqual(np.frombuffer(mix(r,[r],10,include_self=True),dtype="<i2")[0],500)
    def test_protocol(self):
        r=Rover(dict(name="a"))
        r.command(dict(type="drive",driveDirect=dict(left=200,right=200)))
        self.assertEqual(r.left,200)
        self.assertNotIn("imu",snapshot(r))
        self.assertNotIn("lidar",snapshot(r))
        self.assertEqual(r.hello()["type"],"hello")
        with self.assertRaises(ValueError):validate(dict(width=321))
    def test_navigation(self):
        from navigation import plan
        self.assertTrue(plan((-2,0),(2,0),[(0,0,.5,2,0)]))
