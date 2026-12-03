extends SceneTree

var peer := StreamPeerTCP.new()
var samples := {"map": [], "direct": []}
var wire := {"map": 0, "direct": 0}

func exchange(request: Dictionary) -> Dictionary:
	var data := JSON.stringify(request).to_utf8_buffer()
	peer.put_u32(data.size())
	peer.put_data(data)
	var size := peer.get_u32()
	var reply := peer.get_data(size)
	if size == 0 or reply[0] != OK:
		push_error("Broker disconnected")
		quit(2)
		return {}
	if request.has("route"):
		wire[request.route] += 8 + data.size() + size
	return JSON.parse_string(reply[1].get_string_from_utf8())

func _initialize():
	var args := OS.get_cmdline_user_args()
	if peer.connect_to_host("127.0.0.1", int(args[0])) != OK:
		quit(2)
		return
	while peer.get_status() == StreamPeerTCP.STATUS_CONNECTING:
		peer.poll()
	if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		quit(2)
		return
	peer.set_no_delay(true)
	var start := Time.get_ticks_usec()
	var setup := exchange({"token": args[1]})
	var setup_us := Time.get_ticks_usec()-start
	var handles: Array = setup.handles
	for i in range(1024):
		var idx := (i*37) % handles.size()
		var previous := {}
		for route in (["map", "direct"] if i%2 == 0 else ["direct","map"]):
			start = Time.get_ticks_usec()
			var result := exchange({"route":route, "key":handles[idx] if route=="map" else idx, "rev":setup.revision})
			var elapsed := Time.get_ticks_usec()-start
			if result.is_empty() or (not previous.is_empty() and result != previous):
				quit(3)
				return
			if i >= 32:
				samples[route].append(elapsed)
			previous = result
		if previous.has("value") != (args[2]=="owner" or idx%2==0):
			quit(4)
			return
	var batch_times := {"map": [], "direct": []}
	for i in range(64):
		var previous := {}
		for route in (["map","direct"] if i%2==0 else ["direct","map"]):
			var keys := []
			for j in range(16):
				var index := ((16*i+j)*37)%handles.size()
				keys.append(handles[index] if route=="map" else index)
			start = Time.get_ticks_usec()
			var batch := exchange({"route":route,"keys":keys,"rev":setup.revision})
			var elapsed := Time.get_ticks_usec()-start
			if batch.get("items",[]).size()!=16 or (not previous.is_empty() and previous != batch):
				quit(6)
				return
			for j in range(16):
				var authorized := args[2]=="owner" or (((16*i+j)*37)%handles.size())%2==0
				if batch.items[j].has("value") != authorized:
					quit(7)
					return
			if i>=2:
				batch_times[route].append(float(elapsed)/16)
			previous = batch
	for route in batch_times:
		samples[route+"_batch_us_per_field"] = batch_times[route]
	var stale := exchange({"route":"map","key":handles[0],"rev":0})
	if stale != {"denied":true}:
		quit(5)
		return
	print("RESULT ", JSON.stringify({"samples":samples,"setup_us":setup_us,"wire":wire}))
	quit()
