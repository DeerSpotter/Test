extends SceneTree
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
		print(JSON.stringify({"job":i,"ms":(Time.get_ticks_usec()-start)/1000.0,"fields":fields}))
	quit()
