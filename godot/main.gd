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

func rebuild(layout: Dictionary, catalog: Dictionary):
	clear(objects)
	object_nodes.clear()
	var ground = part({"w":40,"d":40,"h":0.1,"color":layout.floor,"z":-0.05})
	objects.add_child(ground)
	for o in layout.objects:
		var root = Node3D.new()
		objects.add_child(root)
		object_nodes.append(root)
		var asset = o.get("asset","")
		if catalog.has(asset):
			for component in catalog[asset].parts:
				root.add_child(part(component))
		else:
			root.add_child(part({"w":o.w,"d":o.d,"h":o.h,"color":o.color}))
		root.position = Vector3(o.x,o.z,-o.y)
		root.rotation.y = o.get("yaw",0)
	for d in layout.docks:
		objects.add_child(part({"w":0.12,"d":0.12,"h":0.13,"color":"#47b88a","x":d.x-0.22*cos(d.yaw),"y":d.y-0.22*sin(d.yaw),"z":0.065}))
	var daylight = float(layout.get("daylight",1))
	sun.light_energy = 0.15 + daylight * 1.25
	scene_environment.ambient_light_energy = 0.08 + daylight * 0.42

func make_robot(d: Dictionary) -> Node3D:
	var root = Node3D.new()
	robots.add_child(root)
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
	for i in range(min(object_nodes.size(),req.poses.size())):
		object_nodes[i].position = vec(req.poses[i][0])
		object_nodes[i].quaternion = attitude(req.poses[i][1])
	for name in robot_nodes.keys():
		if not req.rovers.has(name) or robot_nodes[name].get_meta("color") != req.rovers[name].config.color:
			robots.remove_child(robot_nodes[name])
			robot_nodes[name].queue_free()
			robot_nodes.erase(name)
	for name in req.rovers:
		var d = req.rovers[name]
		if not robot_nodes.has(name): robot_nodes[name] = make_robot(d)
		var root: Node3D = robot_nodes[name]
		root.position = Vector3(d.x,d.z,-d.y)
		root.quaternion = attitude(d.orientation)
		root.get_node("Headlight").visible = d.light
		var laser = root.get_node("Laser")
		laser.visible = d.get("laser",false) and d.get("laserHit",null) != null
		if laser.visible: laser.global_position = vec(d.laserHit)

func render_request(req: Dictionary):
	sync_scene(req)
	if req.name == "overview":
		viewport.size = Vector2i(640,360)
		camera.position = Vector3(10,14,12)
		camera.look_at(Vector3.ZERO)
		camera.fov = 55
	else:
		var d = req.rovers[req.name]
		var q = attitude(d.orientation)
		var t = deg_to_rad(float(d.tilt))
		viewport.size = Vector2i(int(d.config.width),int(d.config.height))
		camera.position = Vector3(d.x,d.z,-d.y) + q * Vector3(0.19,0.11,0)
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
		busy = true
		render_request(req)
