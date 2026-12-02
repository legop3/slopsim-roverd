"""Content-addressed, self-contained glTF binary assets and portable world packages."""
import base64, hashlib, json, pathlib, struct, os, re, math
MAX_MODEL=20*1024*1024
MAX_PACKAGE=100*1024*1024
ROOT=pathlib.Path(os.getenv("DATA_DIR","data"))/"models"
def inspect_glb(data):
    if len(data)<20 or len(data)>MAX_MODEL: raise ValueError("GLB size outside limits")
    magic,version,total=struct.unpack_from("<4sII",data)
    if magic!=b"glTF" or version!=2 or total!=len(data): raise ValueError("Expected glTF 2.0 binary")
    size,kind=struct.unpack_from("<I4s",data,12)
    if kind!=b"JSON" or size%4 or 20+size>len(data): raise ValueError("Invalid GLB JSON chunk")
    doc=json.loads(data[20:20+size])
    if not isinstance(doc,dict) or doc.get("asset",{}).get("version")!="2.0": raise ValueError("Invalid glTF document")
    if not doc.get("meshes"): raise ValueError("Model contains no meshes")
    if doc.get("extensionsRequired"): raise ValueError("Required glTF extensions are not supported; export uncompressed GLB")
    for item in doc.get("buffers",[])+doc.get("images",[]):
        if "uri" in item: raise ValueError("Use a self-contained GLB with embedded buffers and textures")
    if len(doc.get("nodes",[]))>2000 or len(doc.get("meshes",[]))>500: raise ValueError("Model too complex")
    # glTF accessor metadata is not trusted as a collision boundary; Godot derives actual shapes.
    if len(doc.get("accessors",[]))>5000 or sum(a.get("count",0) for a in doc.get("accessors",[]))>5000000: raise ValueError("Model exceeds geometry budget")
    offset=20+size
    while offset<len(data):
        if offset+8>len(data):raise ValueError("Truncated GLB chunk")
        n,k=struct.unpack_from("<I4s",data,offset)
        if n%4 or offset+8+n>len(data):raise ValueError("Invalid GLB chunk")
        offset+=8+n
    return doc
def model_id(data): return "model-"+hashlib.sha256(data).hexdigest()
def path_for(key):
    if not re.fullmatch(r"model-[0-9a-f]{64}",key): raise ValueError("Invalid model identifier")
    return ROOT/(key+".glb")
def register(data,name,dimensions):
    inspect_glb(data)
    if not isinstance(dimensions,list) or len(dimensions)!=3 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not .01<=v<=40 for v in dimensions): raise ValueError("Invalid dimensions")
    key=model_id(data); ROOT.mkdir(parents=True,exist_ok=True)
    path=path_for(key)
    meta=dict(name=str(name)[:100],dimensions=dimensions)
    if not path.exists():
        tmp=path.with_suffix(".tmp");tmp.write_bytes(data);tmp.replace(path)
    info=path.with_suffix(".json")
    if not info.exists():
        tmp=info.with_suffix(".tmp");tmp.write_text(json.dumps(meta));tmp.replace(info)
    return key
def catalog_entries():
    out={}
    for info in ROOT.glob("model-*.json"):
        key=info.stem
        try:
            path=path_for(key)
            if not path.is_file():continue
            meta=json.loads(info.read_text());w,d,h=meta["dimensions"]
            out[key]=dict(category="Imported",mass=0,model=str(path.resolve()),label=meta["name"],parts=[],object=dict(asset=key,name=meta["name"],x=0,y=0,z=0,w=w,d=d,h=h,color="#ffffff",mass=0,yaw=0))
        except (ValueError,KeyError,OSError,TypeError):continue
    return out
def export_world(layout):
    entries=catalog_entries();models={}
    for key in {o.get("asset") for o in layout["objects"]}:
        if not isinstance(key,str) or not key.startswith("model-"):continue
        if key not in entries:raise ValueError("Missing model: "+key)
        obj=entries[key]["object"]
        models[key]=dict(name=obj["name"],dimensions=[obj["w"],obj["d"],obj["h"]],data=base64.b64encode(path_for(key).read_bytes()).decode("ascii"))
    result=dict(format="slopsim-world",version=1,layout=layout,models=models)
    if sum(len(m["data"]) for m in models.values())>MAX_PACKAGE:raise ValueError("World package too large")
    return result
def import_world(package):
    if package.get("format")!="slopsim-world" or package.get("version")!=1:raise ValueError("Unsupported world package")
    models=package["models"]
    if not isinstance(models,dict) or len(models)>500:raise ValueError("Invalid model manifest")
    staged=[]
    total=0
    for key,meta in models.items():
        data=base64.b64decode(meta["data"],validate=True);total+=len(data)
        if total>MAX_PACKAGE or model_id(data)!=key:raise ValueError("Model hash or package size mismatch")
        inspect_glb(data)
        staged.append((data,meta["name"],meta["dimensions"]))
    for data,name,dims in staged:register(data,name,dims)
    return package["layout"]
