"""Operator commands. Keep key files and plaintext review drafts outside the client."""
import argparse
from contextlib import ExitStack
from contextlib import closing
import hashlib
import json
from pathlib import Path
from time import perf_counter

from .ingest import propose
from .review import build_reviewed
from .store import Store, build, create_key, native_fields


def main():
    parser = argparse.ArgumentParser(prog="regionvault")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("key").add_argument("key", type=Path)
    legacy = commands.add_parser("migrate")
    legacy.add_argument("key", type=Path)
    legacy.add_argument("--archive", type=Path, required=True)
    legacy.add_argument("--out", type=Path, required=True)
    legacy.add_argument("--document", required=True)
    legacy.add_argument("--revision", required=True)
    draft = commands.add_parser("draft")
    draft.add_argument("pdf", type=Path)
    for name in ("import", "reviewed", "inventory"):
        cmd = commands.add_parser(name)
        cmd.add_argument("key", type=Path)
        cmd.add_argument("--revision", required=True)
        if name == "inventory":
            cmd.add_argument("--archive", type=Path, required=True)
            cmd.add_argument("--id", required=True)
        else:
            cmd.add_argument("--pdf", type=Path, required=True)
            cmd.add_argument("--out", type=Path, required=True)
            if name == "import":
                cmd.add_argument("--format-version", type=int, choices=(1, 2), default=2)
            else:
                cmd.add_argument("--fields", type=Path, required=True)
    parser.add_argument("--tessdata", help="English Tesseract model directory for reviewed OCR crops")
    args = parser.parse_args()
    if args.action == "key":
        create_key(args.key)
        return
    if args.action == "migrate":
        from .legacy import migrate
        print(json.dumps(migrate(args.archive, args.out, args.key.read_bytes(), args.document, args.revision)))
        return
    if args.action == "inventory":
        with closing(Store(args.archive, args.key.read_bytes(), args.id, args.revision)) as store:
            print(json.dumps([dict(handle=h, alias=store.aliases.get(h), dependencies=store.dependencies.get(h, []))
                              for h in store.handles], indent=2))
        return
    import fitz
    start = perf_counter()
    raw = args.pdf.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with fitz.open(stream=raw, filetype="pdf") as pdf, ExitStack() as stack:
        if args.action == "draft":
            print(json.dumps(dict(document=digest, fields=list(propose(pdf))), indent=2))
            return
        master = args.key.read_bytes()
        if args.action == "reviewed":
            draft = json.loads(args.fields.read_text())
            if draft["document"] != digest:
                raise ValueError("Review draft belongs to another PDF")
            engines = None
            for field in draft["fields"]:
                if not 0 <= field["page"] < len(pdf) or not pdf[field["page"]].rect.contains(fitz.Rect(field["bounds"])):
                    raise ValueError("Field outside PDF page")
                if field.pop("ocr", False):
                    if "value" in field:
                        raise ValueError("Remove the draft value before requesting OCR")
                    if engines is None:
                        from tesserocr import PyTessBaseAPI, PSM
                        from rapidocr_onnxruntime import RapidOCR
                        from .ocr import verified_crop
                        if not args.tessdata:
                            parser.error("Pass --tessdata before reviewed for OCR")
                        api = stack.enter_context(PyTessBaseAPI(path=args.tessdata, lang="eng", psm=PSM.SINGLE_LINE))
                        engines = (api, RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1))
                    field["value"] = verified_crop(pdf[field["page"]], field["bounds"], *engines)
            receipt = build_reviewed(args.out, master, digest, args.revision, draft["fields"])
        else:
            receipt = build(args.out, master, digest, args.revision, native_fields(pdf), args.format_version)
    receipt.update(import_ms=round(1000*(perf_counter()-start), 2),
                   archive_bytes=args.out.stat().st_size, pdf_bytes=len(raw))
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
