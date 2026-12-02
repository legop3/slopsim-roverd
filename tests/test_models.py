import sys, unittest, tempfile, pathlib, json, struct
sys.path.insert(0,"/app")
import modelstore as m
def fixture():
    doc=dict(asset=dict(version="2.0"),meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],nodes=[dict(mesh=0)],scenes=[dict(nodes=[0])],scene=0,buffers=[dict(byteLength=36)],bufferViews=[dict(buffer=0,byteLength=36)],accessors=[dict(bufferView=0,componentType=5126,count=3,type="VEC3",min=[0,0,0],max=[1,1,0])])
    j=json.dumps(doc).encode();j+=b" "*(-len(j)%4)
    b=struct.pack("<9f",0,0,0,1,0,0,0,1,0)
    return struct.pack("<4sII",b"glTF",2,28+len(j)+len(b))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(b),b"BIN\0")+b
class Tests(unittest.TestCase):
    def test_roundtrip(self):
        original=m.ROOT
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            try:
                m.ROOT=pathlib.Path(a)
                data=fixture();key=m.register(data,"Triangle",[1,.01,1])
                layout=dict(objects=[m.catalog_entries()[key]["object"]],docks=[],floor="#aaaaaa")
                pkg=m.export_world(layout)
                m.ROOT=pathlib.Path(b)
                self.assertEqual(m.import_world(pkg),layout)
                self.assertEqual(m.path_for(key).read_bytes(),data)
                with self.assertRaises(ValueError):m.path_for("../bad")
                with self.assertRaises(ValueError):m.inspect_glb(data[:-1])
            finally:m.ROOT=original
