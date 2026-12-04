"""Run python speed_broker.py INPUT.pdf with Godot 4, PyMuPDF and cryptography."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import socket
import socketserver
import statistics
import struct
import subprocess
import tempfile
import threading
from time import perf_counter

import fitz
from run import Context, canonical, seal_region, open_region


def bench(path):
    start = perf_counter()
    records = {}
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            for w in page.get_text("words"):
                if len(records) == 256:
                    break
                handle = secrets.token_hex(16)
                ctx = Context(digest, 1, handle, page.number, tuple(w[:4]))
                key = secrets.token_bytes(32)
                records[handle] = (key, ctx, seal_region(key, ctx, {"value": w[4]}))
            if len(records) == 256:
                break
    if len(records) < 2:
        raise ValueError("Need at least two text fields")
    handles = list(records)
    stats = {"records":len(records),"pdf_bytes":len(data),"import_ms":(perf_counter()-start)*1000,
             "map_payload_bytes":len(canonical({"handles":handles}))}

    def load(selector, allowed):
        key, ctx, packet = records[selector]
        payload = open_region(key, ctx, packet)
        return dict(payload, page=ctx.page, bounds=ctx.bounds, document=ctx.document, rev=1)

    return serve(handles, load, stats)


def serve(handles, load, stats, revision=1):
    tokens = {secrets.token_hex(32): role for role in ("owner","supplier")}
    grants = {"owner":set(handles), "supplier":set(handles[::2])}
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            role = None
            while header := self.rfile.read(4):
                size, = struct.unpack("<I",header)
                if size > 65536:
                    raise ValueError("Request exceeds benchmark limit")
                req = json.loads(self.rfile.read(size))
                reply = {"denied":True}
                if role is None:
                    role = tokens.get(req.get("token"))
                    if role:
                        reply = {"handles":handles, "revision":revision}
                elif req.get("rev") == revision:
                    def read_field(selector):
                        if req["route"] == "direct":
                            selector = handles[selector] if type(selector) is int and 0 <= selector < len(handles) else None
                        if selector not in grants[role]:
                            return {"denied": True}
                        return load(selector, grants[role])
                    if "keys" in req and len(req["keys"]) == 16:
                        reply = {"items":[read_field(k) for k in req["keys"]]}
                    elif "key" in req:
                        reply = read_field(req["key"])
                raw = canonical(reply)
                self.wfile.write(struct.pack("<I",len(raw))+raw)

    client = Path(__file__).with_name("speed_client.gd").resolve()
    with socketserver.TCPServer(("127.0.0.1",0),Handler) as server, tempfile.TemporaryDirectory() as tmp:
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            for token, role in tokens.items():
                start = perf_counter()
                proc = subprocess.run(["godot","--headless","--path",tmp,"--script",str(client),"--",
                                       str(server.server_address[1]),token,role],capture_output=True,text=True,timeout=60)
                if proc.returncode:
                    raise RuntimeError(proc.stderr+proc.stdout)
                report = json.loads(next(s[7:] for s in proc.stdout.splitlines() if s.startswith("RESULT ")))
                stats[role] = {"client_total_ms":round(1000*(perf_counter()-start),1),
                               "map_setup_us":report["setup_us"]}
                for route, values in report["samples"].items():
                    ordered = sorted(values)
                    stats[role][route] = {"samples":len(values),"median_us":statistics.median(values),
                                          "p95_us":ordered[int(.95*(len(values)-1))]}
        finally:
            server.shutdown()
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf",type=Path)
    print(json.dumps(bench(parser.parse_args().pdf),indent=2))
