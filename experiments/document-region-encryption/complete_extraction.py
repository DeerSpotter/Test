"""Time all pressure fields of paired native and image-only PDFs through Godot."""
import argparse
import hashlib
import importlib.util
import os
import gaze_scan
import json
import math
from pathlib import Path
import random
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
from blind_lookup import png, render, words
from revision_trial import page_data, read, rapid_read, RapidOCR, onnxruntime
from run import Context, canonical, open_region, seal_region


def prepare(root, seed=982366):
    rng = random.Random(seed)
    jobs = []
    for i in range(24):
        bundles = [(d,r,page_data(rng,d,r,bool((i+j)%2),rng.randrange(35)))
                   for j,(d,r) in enumerate([("P417","A"),("P417","B"),("P812","B")])]
        rng.shuffle(bundles)
        for scan in ([False,True] if i%2==0 else [True,False]):
            path = root/f"{i}-{scan}.pdf"
            truth = {}
            with fitz.open() as out:
                for index,(doc,rev,(raw,image,rows,_)) in enumerate(bundles):
                    if scan:
                        page = out.new_page(width=image.width,height=image.height)
                        page.insert_image(page.rect,stream=png(image))
                    else:
                        with fitz.open(stream=raw,filetype="pdf") as src:
                            out.insert_pdf(src)
                    for station,(value,unit,_,_) in rows.items():
                        truth[doc,rev,station] = (value,unit,index)
                out.save(path)
            jobs.append((path,scan,truth))
    return jobs


def process(path, engine, grants):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    pages,images = [],[]
    with fitz.open(stream=raw,filetype="pdf") as pdf:
        for page in pdf:
            extracted = [(w[4],*w[:4]) for w in page.get_text("words")]
            image = None
            if not extracted:
                image = render(page)
                extracted = words("scan",image)
            pages.append(extracted)
            images.append(image)
    fields = []
    for req in sorted(grants):
        found = read(pages,req,grants)
        if not found:
            continue
        idx,doc,rev,station,value,unit,left,right,cy = found
        number = next(w for w in pages[idx] if w[0]==value and w[1]==left and (w[2]+w[4])/2==cy)
        if images[idx] is not None and rapid_read(engine,images[idx].crop(number[1:])) != value:
            continue
        ctx = Context(digest,1,secrets.token_hex(16),idx,(left,number[2],right,number[4]))
        key = secrets.token_bytes(32)
        payload = dict(doc=doc,revision=rev,station=station,value=value,unit=unit,page=idx)
        packet = seal_region(key,ctx,payload)
        fields.append(open_region(key,ctx,packet))
    return fields


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full-page", action="store_true")
    parser.add_argument("--tessdata", help="Enable persistent gaze OCR using tesserocr and this English model directory")
    parser.add_argument("--sheet", action="store_true", help="Use the original batched gaze reader")
    parser.add_argument("--seed", type=int, default=982366)
    parser.add_argument("--archive-dir", type=Path, help="Persist accepted gaze fields and receipts")
    parser.add_argument("--archive-key", type=Path)
    args = parser.parse_args()
    if bool(args.archive_dir) != bool(args.archive_key) or (args.archive_dir and args.full_page):
        parser.error("Use --archive-dir and --archive-key together on a gaze run")
    if args.archive_dir:
        from regionvault import build_reviewed
        args.archive_dir.mkdir(parents=True, exist_ok=False)
        archive_key = args.archive_key.read_bytes()
    onnxruntime.disable_telemetry_events()
    start = perf_counter()
    engine = RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
    api = None
    models = Path(args.tessdata or os.getenv("TESSDATA_PREFIX") or "/usr/share/tesseract-ocr/5/tessdata")
    available = importlib.util.find_spec("tesserocr") and (models / "eng.traineddata").is_file()
    if not args.full_page and not args.sheet and (args.tessdata or available):
        from tesserocr import PyTessBaseAPI, PSM
        api = PyTessBaseAPI(path=str(models), lang="eng", psm=PSM.SINGLE_LINE)
    print("Scan reader", "full page" if args.full_page else "adaptive gaze" if api else "sheet gaze")
    init_ms = 1000*(perf_counter()-start)
    session = secrets.token_hex(32)
    grants = {(d,r,s) for d,r in [("P417","A"),("P417","B"),("P812","B")]
              for s in ("Alpha","Bravo","Delta")}
    with tempfile.TemporaryDirectory() as tmp:
        jobs = prepare(Path(tmp), args.seed)
        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                self.request.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                pending = {}
                while header := self.rfile.read(4):
                    size, = struct.unpack("<I",header)
                    if size > 65536:
                        raise ValueError("Invalid request size")
                    req = json.loads(self.rfile.read(size))
                    if req["session"] != session:
                        raise PermissionError("Invalid session")
                    job = req["job"]
                    path, scan, _ = jobs[job]
                    if not args.full_page and scan:
                        if "points" in req:
                            state = pending.pop(job)
                            records = [] if args.archive_dir else None
                            reply = canonical(gaze_scan.extract(state, req["points"], engine, grants, api, records))
                            if records:
                                target = args.archive_dir / f"scan-{job}.sqlite"
                                receipt = build_reviewed(target, archive_key, state[0], "benchmark-1", records)
                                target.with_suffix(".json").write_bytes(canonical(receipt))
                        else:
                            svg, pending[job] = gaze_scan.prepare_map(path)
                            reply = canonical({"svg":svg})
                    else:
                        reply = canonical(process(path,engine,grants))
                    self.wfile.write(struct.pack("<I",len(reply))+reply)
        with socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                gd = Path(__file__).with_name("extraction_client.gd").resolve()
                proc = subprocess.run(["godot","--headless","--path",tmp,"--script",str(gd),"--",
                    str(server.server_address[1]),session,str(len(jobs))],capture_output=True,text=True,timeout=120)
                if proc.returncode:
                    raise RuntimeError(proc.stderr+proc.stdout)
            finally:
                server.shutdown()
                if api is not None:
                    api.End()
        results = [json.loads(s) for s in proc.stdout.splitlines() if s.startswith("{")]
        if [r["job"] for r in results] != list(range(len(jobs))):
            raise RuntimeError("Missing Godot deliveries")
        print("Model initialization ms",round(init_ms,1))
        for scan in (False,True):
            elapsed, exact, wrong, missing, complete = [],0,0,0,0
            for r in results:
                _, mode, truth = jobs[r["job"]]
                if mode != scan:
                    continue
                elapsed.append(r["ms"])
                seen = set()
                hits = 0
                for f in r["fields"]:
                    k = f["doc"],f["revision"],f["station"]
                    if k not in seen and truth.get(k)==(f["value"],f["unit"],f["page"]):
                        hits += 1
                    else:
                        wrong += 1
                    seen.add(k)
                exact += hits
                missing += len(truth.keys()-seen)
                complete += hits==len(truth) and len(r["fields"])==len(truth)
            print("scan" if scan else "native",dict(median_ms=statistics.median(elapsed),
                  p95_ms=sorted(elapsed)[math.ceil(.95*len(elapsed))-1],exact=exact,
                  wrong=wrong,missing=missing,complete_documents=complete,documents=len(elapsed)))
if __name__=="__main__":
    main()
