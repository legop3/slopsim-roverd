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
