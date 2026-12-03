extends Node2D

var actor := CharacterBody2D.new()
var request := HTTPRequest.new()
var regions: Array[Dictionary] = []
var ticks := 0
var port := 0
var failures := 0
var approaching := false
var gaze_target := Vector2.ZERO
var review_queue: Array[Dictionary] = []
var conversion_queue: Array[Dictionary] = []
var translation_queue: Array[Dictionary] = []
var simulation_queue: Array[Dictionary] = []
var active_page: Dictionary = {}

func _physics_process(delta: float) -> void:
	ticks += 1
	if approaching:
		actor.velocity = (gaze_target - actor.position).limit_length(120.0 * delta) / delta
	actor.move_and_slide()

func _ready() -> void:
	add_child(actor)
	var camera := Camera2D.new()
	actor.add_child(camera)
	request.use_threads = true
	request.timeout = 5
	add_child(request)
	port = OS.get_cmdline_user_args()[0].to_int()
	run()

func check(pass_condition: bool, message: String) -> void:
	if pass_condition:
		print("PASS ", message)
	else:
		push_error("FAIL " + message)
		failures += 1

func api(path: String) -> Dictionary:
	var start := Time.get_ticks_usec()
	var first_tick := ticks
	var code := request.request("http://127.0.0.1:%d%s" % [port, path])
	if code != OK:
		check(false, "HTTP submission error " + str(code))
		return {}
	var reply: Array = await request.request_completed
	if reply[0] != HTTPRequest.RESULT_SUCCESS or reply[1] != 200:
		check(false, "HTTP result " + str(reply.slice(0, 2)))
		return {}
	var decoded: Dictionary = JSON.parse_string(reply[3].get_string_from_utf8())
	decoded["godot_ms"] = (Time.get_ticks_usec() - start) / 1000.0
	decoded["physics_ticks"] = ticks - first_tick
	return decoded

func import_map(svg: String) -> void:
	regions.clear()
	var parser := XMLParser.new()
	if parser.open_buffer(svg.to_utf8_buffer()) != OK:
		check(false, "SVG parser open")
		return
	while parser.read() == OK:
		if parser.get_node_type() != XMLParser.NODE_ELEMENT:
			continue
		var name := parser.get_node_name()
		if name != "text" and name != "rect":
			continue
		var rect := Rect2(
			parser.get_named_attribute_value("x").to_float(),
			parser.get_named_attribute_value("y").to_float(),
			parser.get_named_attribute_value("width").to_float(),
			parser.get_named_attribute_value("height").to_float()
		)
		if name == "text":
			parser.read()
			regions.append({"kind":"text", "rect":rect, "text":parser.get_node_data()})
		else:
			var kind := parser.get_named_attribute_value("data-kind")
			var index := parser.get_named_attribute_value_safe("data-index").to_int()
			regions.append({"kind":kind, "rect":rect, "index":index})

func open_page(key: String, page: int) -> Dictionary:
	finish_page()
	review_queue.push_back({"doc": key, "page": page, "stages": []})
	var job: Dictionary = review_queue.pop_front()
	var page_query := "?doc=%s&page=%d" % [job["doc"], job["page"]]
	var review := await api("/review" + page_query)
	if review.is_empty():
		return {}
	job["stages"].append("graphics review")
	job["review"] = review
	conversion_queue.push_back(job)

	job = conversion_queue.pop_front()
	var response := await api("/map" + page_query)
	if response.is_empty():
		return response
	check(job["review"]["excluded_graphics"] == response["excluded_graphics"], "conversion honored the graphics review")
	job["stages"].append("conversion")
	job["map"] = response
	translation_queue.push_back(job)

	job = translation_queue.pop_front()
	var start := Time.get_ticks_usec()
	import_map(job["map"]["svg"])
	job["stages"].append("scene translation")
	simulation_queue.push_back(job)

	active_page = simulation_queue.pop_front()
	active_page["stages"].append("simulation")
	print("MAP ", key, " page=", page + 1, "/", int(response["page_count"]),
		" svgz_bytes=", int(response["svgz_bytes"]), " server_ms=", response["map_ms"],
		" roundtrip_ms=", response["godot_ms"], " godot_parse_ms=", (Time.get_ticks_usec() - start) / 1000.0,
		" regions=", regions.size(), " draws=", int(response["drawings"]),
		" images=", int(response["image_count"]), " excluded=", JSON.stringify(response["excluded_graphics"]))
	return response

func finish_page() -> void:
	if active_page.is_empty():
		return
	var stages: Array = active_page["stages"]
	stages.append("finish")
	check(stages == ["graphics review", "conversion", "scene translation", "simulation", "finish"],
		"page passed all pipeline stages in order")
	print("PIPELINE ", active_page["doc"], ":", int(active_page["page"]) + 1,
		" source=", active_page["review"]["review_source"], " stages=", JSON.stringify(stages))
	active_page = {}

func look(point: Vector2) -> Dictionary:
	actor.position = point - Vector2(10, 0)
	gaze_target = point
	approaching = true
	for i in range(6):
		await get_tree().physics_frame
	await get_tree().process_frame
	approaching = false
	actor.velocity = Vector2.ZERO
	var hit := actor.get_global_transform() * Vector2(0, 0)
	for kind in ["text", "image", "geometry"]:
		for entry in regions:
			if entry["kind"] == kind and entry["rect"].has_point(hit):
				var target := entry.duplicate()
				target["focus"] = hit
				return target
	return {}

func raster(doc: String, entry: Dictionary, mode: String, size := Vector2i(76, 25)) -> Dictionary:
	if entry.get("kind") != "image":
		check(false, "camera acquired raster " + mode)
		return {}
	actor.velocity = Vector2(90, 0)
	var before := actor.position
	var path := "/ocr?doc=%s&page=0&region=%d&mode=%s" % [doc, entry["index"], mode]
	if mode == "focus":
		var point: Vector2 = entry["focus"]
		path += "&x=%.4f&y=%.4f&w=%d&h=%d" % [point.x, point.y, size.x, size.y]
		print("CAMERA_FOCUS ", point)
	var response := await api(path)
	actor.velocity = Vector2.ZERO
	if response.is_empty():
		return response
	print("OCR ", mode, " server_ms=", response["job_ms"], " roundtrip_ms=", response["godot_ms"],
		" ticks=", int(response["physics_ticks"]), " movement=", actor.position.distance_to(before),
		" source_pixels=", response["image_px"], " cached=", response["cache_hit"], " invoked=", response["ocr_invoked"])
	print("OCR_TEXT ", JSON.stringify(response["ocr"]))
	if response.has("pixel_gate"):
		print("PIXEL_GATE ", JSON.stringify(response["pixel_gate"]))
	if response.has("verification"):
		print("MEASUREMENT ", JSON.stringify(response["verification"]))
	if response["ocr_invoked"] and not response["cache_hit"]:
		check(response["physics_ticks"] >= 2 and actor.position.x > before.x, "actor kept moving during " + mode + " OCR")
	return response

func run() -> void:
	var schematic := await open_page("schematic", 0)
	check(int(schematic.get("image_count", 0)) == 2, "kept both schematic QR graphics")
	var label := await look(Vector2(102.0, 59.5))
	check(label.get("text", "") == "AMS1117-3.3V", "native schematic label " + str(label.get("text", "")))
	var guide := await open_page("guide", 0)
	var expected_strip := not OS.has_environment("DOCUMENT_OCR_STRIP_GRAPHICS") or OS.get_environment("DOCUMENT_OCR_STRIP_GRAPHICS") == "1"
	var excluded: Array = guide.get("excluded_graphics", [])
	check(excluded.size() == int(expected_strip), "expected preflight exclusions")
	check(int(guide.get("image_count", 0)) == 4 - int(expected_strip), "retained expected guide graphics")
	var illustration := await look(Vector2(200, 205))
	check((illustration.get("kind") == "image") != expected_strip, "illustration OCR target matches preflight decision")
	var value := await look(Vector2(59.0, 440.0))
	check(value.get("text", "").trim_suffix(".") == "1.6mm", "native guide measurement " + str(value.get("text", "")))
	var table := await look(Vector2(220, 672))
	var report := await raster("guide", table, "table")
	var ocr_text: String = report.get("ocr", "")
	var patterns := ["14[^0-9\\n]*GPIO\\s*25", "26\\s+UART\\s+Rx", "31\\s+5V\\s+Power", "32\\s+5V\\s+Power"]
	for pattern in patterns:
		var expr := RegEx.new()
		expr.compile(pattern)
		check(expr.search(ocr_text) != null, "same-row pin association " + pattern)
	var repeat := await raster("guide", table, "table")
	check(repeat.get("cache_hit", false) and repeat.get("ocr") == ocr_text, "repeat look returned identical cached result")
	var dimensions := await look(Vector2(420, 412))
	var diagram := await raster("guide", dimensions, "contrast")
	var diagram_text: String = diagram.get("ocr", "")
	print("DIMENSION_IN_WHOLE_IMAGE ", "6.6 mm" in diagram_text.replace(",", "."))
	var focused := await look(Vector2(363.32, 492.35))
	var dimension := await raster("guide", focused, "focus")
	var disputed: Dictionary = dimension.get("verification", {})
	check(disputed.get("status") == "uncertain" and disputed.get("reason") == "disagreement"
		and disputed.get("value") == null, "nearby disagreement blocked the 6.6 mm reading")
	var candidates: Array[String] = []
	for sample in disputed.get("samples", []):
		candidates.append(str(sample["reading"]))
	check("6.6 mm" in candidates and "6.0 mm" in candidates, "kept both conflicting readings for review")
	var clear_label := await look(Vector2(376.53, 286.66))
	var clear_read := await raster("guide", clear_label, "focus", Vector2i(120, 25))
	var verified: Dictionary = clear_read.get("verification", {})
	check(verified.get("status") == "accepted" and verified.get("value") == "15.0 mm",
		"three matching readings accepted 15.0 mm")
	var blank_area := await look(Vector2(420, 412))
	var blank_read := await raster("guide", blank_area, "focus")
	var missing: Dictionary = blank_read.get("verification", {})
	var gate_enabled := not OS.has_environment("DOCUMENT_OCR_TILE_GATE") or OS.get_environment("DOCUMENT_OCR_TILE_GATE") == "1"
	var expected_blank_reason := "blank_tiles" if gate_enabled else "unreadable_sample"
	check(missing.get("status") == "uncertain" and missing.get("reason") == expected_blank_reason
		and missing.get("value") == null, "blank crop yielded no confirmed measurement")
	check(blank_read.get("ocr_invoked") == (not gate_enabled), "blank look used expected OCR route")
	var catalog := await open_page("catalog", 3688)
	check(int(catalog.get("page_count", 0)) == 3689 and int(catalog.get("drawings", 0)) > 0, "on-demand jump to vector-only page 3,689")
	if regions.size() > 0:
		var rect: Rect2 = regions[0]["rect"]
		var shape := await look(rect.get_center())
		check(shape.get("kind") == "geometry", "character hit a region on the vector-only page")
	finish_page()
	print("TEST_DONE failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
