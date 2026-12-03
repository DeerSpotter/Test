extends SceneTree
func gaze(svg: String) -> Array:
	var actor := CharacterBody2D.new()
	var parser := XMLParser.new()
	var points := []
	parser.open_buffer(svg.to_utf8_buffer())
	while parser.read() == OK:
		if parser.get_node_type() != XMLParser.NODE_ELEMENT or parser.get_node_name() != "rect":
			continue
		var rect := Rect2(parser.get_named_attribute_value("x").to_float(),
			parser.get_named_attribute_value("y").to_float(),
			parser.get_named_attribute_value("width").to_float(),
			parser.get_named_attribute_value("height").to_float())
		actor.position = rect.get_center()
		points.append([parser.get_named_attribute_value("id"),parser.get_named_attribute_value("page").to_int(),
			actor.position.x,actor.position.y])
	actor.free()
	return points

func _initialize():
	var args := OS.get_cmdline_user_args()
	var peer := StreamPeerTCP.new()
	peer.connect_to_host("127.0.0.1", int(args[0]))
	while peer.get_status() == StreamPeerTCP.STATUS_CONNECTING:
		peer.poll()
	if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		quit(2)
		return
	peer.set_no_delay(true)
	for i in range(int(args[2])):
		var start := Time.get_ticks_usec()
		var data := JSON.stringify({"session":args[1],"job":i}).to_utf8_buffer()
		peer.put_u32(data.size())
		peer.put_data(data)
		var size := peer.get_u32()
		if size == 0:
			quit(3)
			return
		var reply := peer.get_data(size)
		if reply[0] != OK:
			quit(4)
			return
		var fields = JSON.parse_string(reply[1].get_string_from_utf8())
		if fields is Dictionary and fields.has("svg"):
			var request := {"session":args[1],"job":i,"points":gaze(fields.svg)}
			data = JSON.stringify(request).to_utf8_buffer()
			peer.put_u32(data.size())
			peer.put_data(data)
			size = peer.get_u32()
			reply = peer.get_data(size)
			if size == 0 or reply[0] != OK:
				quit(5)
				return
			fields = JSON.parse_string(reply[1].get_string_from_utf8())
		print(JSON.stringify({"job":i,"ms":(Time.get_ticks_usec()-start)/1000.0,"fields":fields}))
	quit()
