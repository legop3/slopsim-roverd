extends Node
# Local TCP request/reply, big endian length then JSON request / RGB response.
var listener := TCPServer.new()
var peer: StreamPeerTCP
var viewport: SubViewport
var scene_root: Node3D
var objects: Node3D
var robots: Node3D
var camera: Camera3D
var sun: DirectionalLight3D
var scene_environment: Environment
var revision := -1
var object_nodes: Array[Node3D] = []
var robot_nodes := {}
var pending_size := -1
var busy := false
var layout_data := {}
var control_time := 0.0
var sim_paused := false
var sim_speed := 1.0

func _ready():
	viewport = SubViewport.new()
	viewport.size = Vector2i(640, 360)
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(viewport)
	scene_root = Node3D.new()
	viewport.add_child(scene_root)
	objects = Node3D.new()
	robots = Node3D.new()
	scene_root.add_child(objects)
	scene_root.add_child(robots)
	camera = Camera3D.new()
	camera.near = 0.025
	camera.far = 80
	scene_root.add_child(camera)
	camera.current = true
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, -35, 0)
	sun.shadow_enabled = true
	scene_root.add_child(sun)
	var env_node = WorldEnvironment.new()
	scene_environment = Environment.new()
	scene_environment.background_mode = Environment.BG_COLOR
	scene_environment.background_color = Color("#9aafc3")
	scene_environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	scene_environment.ambient_light_color = Color("#e4e9f2")
	scene_environment.ambient_light_energy = 0.45
	env_node.environment = scene_environment
	scene_root.add_child(env_node)
	var port = int(OS.get_environment("SLOPSIM_RENDER_PORT"))
	if port == 0: port = 18892
	if listener.listen(port, "127.0.0.1") != OK:
		get_tree().quit(1)

func vec(a: Array) -> Vector3:
	return Vector3(a[0], a[2], -a[1])

func attitude(a: Array) -> Quaternion:
	return Quaternion(a[0], a[2], -a[1], a[3]).normalized()

func box_mesh(w: float, d: float, h: float) -> BoxMesh:
	var mesh = BoxMesh.new()
	mesh.size = Vector3(w,h,d)
	return mesh

func part(data: Dictionary) -> MeshInstance3D:
	var n = MeshInstance3D.new()
	match data.get("shape", "box"):
		"sphere":
			var m = SphereMesh.new()
			m.radius = float(data.w)/2
			m.height = float(data.h)
			n.mesh = m
		"cylinder":
			var m = CylinderMesh.new()
			m.top_radius = float(data.w)/2
			m.bottom_radius = m.top_radius
			m.height = float(data.h)
			n.mesh = m
		_:
			n.mesh = box_mesh(data.w,data.d,data.h)
	var material = StandardMaterial3D.new()
	material.albedo_color = Color(data.color)
	material.roughness = 0.72
	n.material_override = material
	n.position = Vector3(data.get("x",0),data.get("z",0),-data.get("y",0))
	n.rotation.x = data.get("pitch",0)
	return n

func clear(node: Node3D):
	for child in node.get_children():
		node.remove_child(child)
		child.queue_free()

func solid(root: PhysicsBody3D, mesh: MeshInstance3D):
	var col = CollisionShape3D.new()
	col.shape = mesh.mesh.create_convex_shape()
	col.transform = mesh.transform
	root.add_child(mesh)
	root.add_child(col)

func imported_meshes(node: Node, parent_transform: Transform3D, result: Array):
	var tr = parent_transform
	if node is Node3D: tr = parent_transform * node.transform
	if node is MeshInstance3D and node.mesh != null:
		result.append([node,tr])
	for child in node.get_children(): imported_meshes(child,tr,result)

func import_model(root: PhysicsBody3D, path: String, o: Dictionary) -> bool:
	var doc = GLTFDocument.new()
	var state = GLTFState.new()
	if doc.append_from_file(path,state) != OK: return false
	var model = doc.generate_scene(state)
	if model == null: return false
	var meshes: Array = []
	imported_meshes(model,Transform3D.IDENTITY,meshes)
	if meshes.is_empty():
		model.free()
		return false
	var bounds = AABB()
	var first = true
	for item in meshes:
		var mesh: MeshInstance3D = item[0]
		var tr: Transform3D = item[1]
		var bb = tr * mesh.get_aabb()
		bounds = bb if first else bounds.merge(bb)
		first = false
	var center = bounds.get_center()
	center.y = bounds.position.y
	var scale_vector = Vector3(float(o.get("sx",1)),float(o.get("sz",1)),float(o.get("sy",1)))
	var normalize = Transform3D(Basis.from_scale(scale_vector),-center*scale_vector)
	for item in meshes:
		var original: MeshInstance3D = item[0]
		var tr: Transform3D = normalize * item[1]
		var visual = MeshInstance3D.new()
		visual.mesh=original.mesh
		visual.transform=tr
		for i in range(original.mesh.get_surface_count()):
			var mat = original.get_surface_override_material(i)
			if mat != null: visual.set_surface_override_material(i,mat)
		root.add_child(visual)
		var faces = original.mesh.get_faces()
		for i in range(faces.size()): faces[i]=tr*faces[i]
		if faces.size()<3: continue
		var collision = CollisionShape3D.new()
		if root is RigidBody3D:
			var shape = ConvexPolygonShape3D.new()
			shape.points=faces
			collision.shape=shape
		else:
			var shape = ConcavePolygonShape3D.new()
			shape.set_faces(faces)
			collision.shape=shape
		root.add_child(collision)
	model.free()
	return true

func rebuild(layout: Dictionary, catalog: Dictionary):
	layout_data = layout
	clear(objects)
	object_nodes.clear()
	var ground = part({"w":40,"d":40,"h":0.1,"color":layout.floor,"z":-0.05})
	var wood = NoiseTexture2D.new()
	wood.width=512
	wood.height=512
	wood.seamless=true
	var grain=FastNoiseLite.new()
	grain.frequency=0.07
	wood.noise=grain
	var mat: StandardMaterial3D = ground.material_override
	mat.albedo_texture=wood
	mat.uv1_scale=Vector3(16,16,16)
	var floor_body = StaticBody3D.new()
	objects.add_child(floor_body)
	solid(floor_body,ground)
	for o in layout.objects:
		var root: PhysicsBody3D
		if float(o.get("mass",0)) > 0:
			var body = RigidBody3D.new()
			body.mass = float(o.mass)
			body.linear_damp = 0.3
			body.angular_damp = 0.5
			root = body
		else:
			root = StaticBody3D.new()
		objects.add_child(root)
		object_nodes.append(root)
		var physics_material = PhysicsMaterial.new()
		physics_material.friction = clampf(float(o.get("friction",0.6)),0,1)
		physics_material.bounce = float(o.get("restitution",0.2))
		if root is RigidBody3D or root is StaticBody3D: root.physics_material_override=physics_material
		var asset = o.get("asset","")
		if catalog.has(asset) and catalog[asset].has("model"):
			if not import_model(root,catalog[asset].model,o):
				push_error("Failed to load imported model: "+asset)
				solid(root,part({"w":o.w,"d":o.d,"h":o.h,"color":"#ff00ff","z":float(o.h)/2}))
		elif catalog.has(asset):
			for component in catalog[asset].parts:
				var scaled = component.duplicate()
				for pair in [["x","sx"],["y","sy"],["z","sz"],["w","sx"],["d","sy"],["h","sz"]]:
					scaled[pair[0]]=float(component[pair[0]])*float(o.get(pair[1],1))
				solid(root,part(scaled))
		else:
			solid(root,part({"w":float(o.w)*float(o.get("sx",1)),"d":float(o.d)*float(o.get("sy",1)),"h":float(o.h)*float(o.get("sz",1)),"color":o.color}))
		root.position = Vector3(o.x,o.z,-o.y)
		root.rotation.y = o.get("yaw",0)
	for d in layout.docks:
		objects.add_child(part({"w":0.12,"d":0.12,"h":0.13,"color":"#47b88a","x":d.x-0.22*cos(d.yaw),"y":d.y-0.22*sin(d.yaw),"z":0.065}))
	var daylight = float(layout.get("daylight",1))
	sun.light_energy = 0.15 + daylight * 1.25
	scene_environment.ambient_light_energy = 0.08 + daylight * 0.42

func make_robot(d: Dictionary) -> Node3D:
	var root = CharacterBody3D.new()
	root.floor_snap_length = 0.025
	root.floor_max_angle = deg_to_rad(35.0)
	root.safe_margin = 0.001
	robots.add_child(root)
	var collision = CollisionShape3D.new()
	var chassis = CylinderShape3D.new()
	chassis.radius = 0.18
	chassis.height = 0.15
	collision.shape = chassis
	root.add_child(collision)
	root.position = Vector3(d.x,d.z,-d.y)
	root.rotation.y = d.yaw
	root.set_meta("spawn",d.spawn)
	root.set_meta("command",d)
	root.set_meta("motion",Vector2.ZERO)
	root.set_meta("increments",Vector4.ZERO)
	root.set_meta("bumps",Vector2.ZERO)
	root.add_child(part({"shape":"cylinder","w":0.36,"d":0.36,"h":0.15,"color":d.config.color}))
	root.add_child(part({"w":0.07,"d":0.15,"h":0.07,"color":"#20252b","x":0.16,"z":0.055}))
	var lamp = SpotLight3D.new()
	lamp.name = "Headlight"
	lamp.position = Vector3(0.19,0.06,0)
	lamp.rotation.y = -PI/2
	lamp.spot_range = 8.0
	lamp.spot_angle = 38.0
	lamp.light_energy = 4.0
	lamp.shadow_enabled = true
	root.add_child(lamp)
	var laser = MeshInstance3D.new()
	laser.name = "Laser"
	var dot = SphereMesh.new()
	dot.radius = 0.012
	dot.height = 0.024
	laser.mesh = dot
	var mat = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color.RED
	laser.material_override = mat
	root.add_child(laser)
	laser.visible = false
	root.set_meta("color",d.config.color)
	return root

func sync_scene(req: Dictionary):
	if revision != int(req.revision):
		rebuild(req.layout,req.catalog)
		revision = int(req.revision)
	control_time = 0.0
	sim_paused = req.get("paused",false)
	sim_speed = float(req.get("speed",1))
	for name in robot_nodes.keys():
		if not req.rovers.has(name) or robot_nodes[name].get_meta("spawn") != req.rovers[name].spawn:
			robots.remove_child(robot_nodes[name])
			robot_nodes[name].queue_free()
			robot_nodes.erase(name)
	for name in req.rovers:
		var d = req.rovers[name]
		if not robot_nodes.has(name): robot_nodes[name] = make_robot(d)
		var root: CharacterBody3D = robot_nodes[name]
		root.set_meta("command",d)
		root.get_node("Headlight").visible = d.light

func ray(root: CharacterBody3D, a: Vector3, b: Vector3) -> Dictionary:
	var query = PhysicsRayQueryParameters3D.create(a,b)
	query.exclude = [root.get_rid()]
	return root.get_world_3d().direct_space_state.intersect_ray(query)

func _physics_process(delta):
	control_time += delta
	for root in robot_nodes.values():
		var d: Dictionary = root.get_meta("command")
		var old: Vector3 = root.position
		var motion: Vector2 = root.get_meta("motion")
		var target = Vector2((float(d.left)+float(d.right))/2000.0,(float(d.right)-float(d.left))/280.0)
		if sim_paused or control_time > 0.7: target = Vector2.ZERO
		var dt = delta * sim_speed
		motion.x = move_toward(motion.x,target.x,1.8*dt)
		motion.y = move_toward(motion.y,target.y,8.0*dt)
		if sim_paused:
			root.velocity = Vector3.ZERO
			continue
		root.rotation.y += motion.y * dt
		var direction: Vector3 = root.basis.x
		root.velocity.x = direction.x * motion.x * sim_speed
		root.velocity.z = direction.z * motion.x * sim_speed
		if root.is_on_floor(): root.velocity.y = -0.05
		else: root.velocity.y -= 9.81*delta
		root.move_and_slide()
		var measured = (root.position-old).dot(direction)/maxf(dt,0.0001)
		var bumps = Vector2.ZERO
		for i in range(root.get_slide_collision_count()):
			var hit = root.get_slide_collision(i)
			if abs(hit.get_normal().y)>0.65: continue
			var side: Vector3 = root.to_local(hit.get_position())
			if side.x < -0.04: continue
			if side.z <= 0.035: bumps.x = 1
			if side.z >= -0.035: bumps.y = 1
			var collider = hit.get_collider()
			if collider is RigidBody3D: collider.apply_central_force(-hit.get_normal()*minf(12,absf(motion.x)*30))
		root.set_meta("motion",motion)
		root.set_meta("measured",Vector2(measured*1000,motion.y*140))
		root.set_meta("bumps",bumps)
		var inc: Vector4 = root.get_meta("increments")
		inc.x += measured*dt*1000
		inc.y += rad_to_deg(motion.y*dt)
		inc.z += (measured-motion.y*0.14)*dt*508.8/(PI*0.072)
		inc.w += (measured+motion.y*0.14)*dt*508.8/(PI*0.072)
		root.set_meta("increments",inc)
		root.set_meta("sensors",sense(root,d))

func sense(root: CharacterBody3D,d: Dictionary) -> Dictionary:
	var proximity = {}
	var cliffs = {}
	var signals = {}
	var drops = {}
	var names = ["left","frontLeft","centerLeft","centerRight","frontRight","right"]
	for i in range(6):
		var a = deg_to_rad(75.0-i*30.0)
		var dir = Vector3(cos(a),0,-sin(a))
		var start: Vector3 = root.to_global(dir*0.185)
		var end: Vector3 = root.to_global(dir*0.8)
		var hit = ray(root,start,end)
		proximity[names[i]] = 0 if hit.is_empty() else roundi(4095*pow(1-start.distance_to(hit.position)/0.615,2))
	var angles = [95,35,-35,-95]
	var keys = ["Left","FrontLeft","FrontRight","Right"]
	for i in range(4):
		var a = deg_to_rad(angles[i])
		var start: Vector3 = root.to_global(Vector3(0.185*cos(a),0.02,-0.185*sin(a)))
		var hit = ray(root,start,start-Vector3(0,0.26,0))
		var frac = 1.0 if hit.is_empty() else start.distance_to(hit.position)/0.26
		cliffs[keys[i]] = frac>0.7
		signals[keys[i]] = roundi(4095*pow(1-frac,2))
	for i in range(2):
		var start: Vector3 = root.to_global(Vector3(0,0,-0.14 if i==0 else 0.14))
		var hit = ray(root,start,start-Vector3(0,0.24,0))
		drops["wheelDropLeft" if i==0 else "wheelDropRight"] = hit.is_empty() or start.distance_to(hit.position)>0.16
	var ir = {"infraredCharacterOmni":0,"infraredCharacterLeft":0,"infraredCharacterRight":0}
	for dock in layout_data.get("docks",[]):
		var offset = Vector2(root.position.x-float(dock.x),-root.position.z-float(dock.y))
		var distance = offset.length()
		var front = offset.dot(Vector2(cos(dock.yaw),sin(dock.yaw)))
		var side = offset.dot(Vector2(-sin(dock.yaw),cos(dock.yaw)))
		if distance>2 or (distance>0.45 and (front<0 or abs(side)>front*0.7)): continue
		var target = Vector3(dock.x,root.position.y,-dock.y)
		if distance>0.45 and not ray(root,root.position,target).is_empty(): continue
		var code = 160+int(distance<0.45)+4*int(front>=0 and side>=-0.12)+8*int(front>=0 and side<=0.12)
		ir.infraredCharacterOmni=code
		var bearing: Vector3 = root.to_local(target)
		if bearing.x>0:
			if bearing.z<=0.1: ir.infraredCharacterLeft=code
			if bearing.z>=-0.1: ir.infraredCharacterRight=code
		break
	var dirt = 0
	var virtual_wall = false
	for o in layout_data.get("objects",[]):
		var offset = Vector2(root.position.x-float(o.x),-root.position.z-float(o.y))
		if o.get("asset","")=="dirt-patch" and offset.length()<0.45:
			dirt=maxi(dirt,int(o.get("dirt",255)))
			if d.brushes.main!=0 or d.brushes.side!=0 or d.brushes.vacuum!=0: o.dirt=maxi(0,int(o.get("dirt",255))-1)
		if o.get("asset","")=="virtual-wall":
			var a = float(o.get("yaw",0))
			var along = offset.dot(Vector2(cos(a),sin(a)))
			if along>0 and along<3 and abs(offset.dot(Vector2(-sin(a),cos(a))))<0.17: virtual_wall=true
	if virtual_wall: ir.infraredCharacterOmni=162
	var laser = root.get_node("Laser")
	laser.visible=false
	if d.laser:
		var t = deg_to_rad(float(d.tilt))
		var start: Vector3 = root.to_global(Vector3(0.19,0.11,0))
		var hit = ray(root,start,start+root.basis*Vector3(cos(t),sin(t),0)*20)
		if not hit.is_empty():
			laser.global_position=hit.position+hit.normal*0.003
			laser.visible=true
	return {"proximity":proximity,"cliffs":cliffs,"cliff_signals":signals,"wheel_drops":drops,"ir":ir,"dirt":dirt,"virtual_wall":virtual_wall}

func state_reply():
	var poses = []
	for o in object_nodes:
		var q = o.quaternion
		poses.append([[o.position.x,-o.position.z,o.position.y],[q.x,-q.z,q.y,q.w]])
	var result = {}
	for name in robot_nodes:
		var root: CharacterBody3D = robot_nodes[name]
		var d: Dictionary = root.get_meta("command")
		var q = root.quaternion
		var inc: Vector4 = root.get_meta("increments")
		var m: Vector2 = root.get_meta("measured",Vector2.ZERO)
		var bumps: Vector2 = root.get_meta("bumps")
		var sensors: Dictionary = root.get_meta("sensors",{})
		var out = {"spawn":d.spawn,"x":root.position.x,"y":-root.position.z,"z":root.position.y,"yaw":root.rotation.y,"orientation":[q.x,-q.z,q.y,q.w],"speed":m.x,"turn":m.y,"distance":inc.x,"angle":inc.y,"enc_left":inc.z,"enc_right":inc.w,"bump_left":bumps.x>0,"bump_right":bumps.y>0,"wheel_current":[minf(1200,abs(d.left)*0.45+abs(d.left-m.x+m.y)*3),minf(1200,abs(d.right)*0.45+abs(d.right-m.x-m.y)*3)]}
		out.merge(sensors)
		result[name]=out
		root.set_meta("increments",Vector4.ZERO)
	return {"generation":revision,"poses":poses,"rovers":result}

func render_request(req: Dictionary):
	if req.name == "overview":
		viewport.size = Vector2i(640,360)
		camera.position = Vector3(10,14,12)
		camera.look_at(Vector3.ZERO)
		camera.fov = 55
	else:
		var d = req.rovers[req.name]
		var body: CharacterBody3D = robot_nodes[req.name]
		var q = body.quaternion
		var t = deg_to_rad(float(d.tilt))
		viewport.size = Vector2i(int(d.config.width),int(d.config.height))
		camera.position = body.position + q * Vector3(0.19,0.11,0)
		camera.look_at(camera.position + q * Vector3(cos(t),sin(t),0), q * Vector3(-sin(t),cos(t),0))
		camera.fov = d.config.fov
	viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	var img = viewport.get_texture().get_image()
	img.convert(Image.FORMAT_RGB8)
	var data = img.get_data()
	if peer != null and peer.get_status() == StreamPeerTCP.STATUS_CONNECTED:
		peer.put_u32(data.size())
		peer.put_data(data)
	busy = false

func _process(_delta):
	if busy: return
	if peer == null:
		if listener.is_connection_available():
			peer = listener.take_connection()
			peer.big_endian = true
			peer.set_no_delay(true)
			pending_size = -1
		return
	peer.poll()
	if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		peer = null
		revision = -1
		return
	if pending_size < 0 and peer.get_available_bytes() >= 4:
		pending_size = peer.get_u32()
		if pending_size <= 0 or pending_size > 16777216:
			peer.disconnect_from_host()
			peer = null
			return
	if pending_size > 0 and peer.get_available_bytes() >= pending_size:
		var result = peer.get_data(pending_size)
		pending_size = -1
		if result[0] != OK: return
		var req = JSON.parse_string(result[1].get_string_from_utf8())
		if typeof(req) != TYPE_DICTIONARY: return
		sync_scene(req)
		if req.name == "state":
			var bytes = JSON.stringify(state_reply()).to_utf8_buffer()
			peer.put_u32(bytes.size())
			peer.put_data(bytes)
		else:
			busy = true
			render_request(req)
