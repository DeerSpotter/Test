"""Exercise selective region disclosure with real AES-GCM and a scripted worker.

The fixture, identity service, region grouping, and worker are synthetic. The
broker is trusted and owns the keys and permissions. The child process receives
only its disclosed input. This process boundary is not an OS sandbox.
"""

import argparse
import base64
from dataclasses import asdict, dataclass, replace
from itertools import combinations
import json
from pathlib import Path
import secrets
import subprocess
import sys
from time import perf_counter
import traceback

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PADDED_BYTES = 512


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True)
class Context:
    document: str
    version: int
    region: str
    page: int
    bounds: tuple


def seal_region(key, context, payload):
    body = canonical(payload)
    if len(body) + 4 > PADDED_BYTES:
        raise ValueError("Region exceeds this fixture's 512 byte padding bucket")
    plaintext = len(body).to_bytes(4, "big") + body
    plaintext += secrets.token_bytes(PADDED_BYTES - len(plaintext))
    # A freshly generated key encrypts exactly one region in this experiment.
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, canonical(asdict(context)))
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def open_region(key, context, encoded):
    packet = base64.b64decode(encoded, validate=True)
    plaintext = AESGCM(key).decrypt(packet[:12], packet[12:], canonical(asdict(context)))
    length = int.from_bytes(plaintext[:4], "big")
    if len(plaintext) != PADDED_BYTES or not 0 < length <= PADDED_BYTES - 4:
        raise ValueError("Invalid authenticated region length")
    return json.loads(plaintext[4:4 + length])


class Denied(Exception):
    """A generic response for forbidden, unknown, or revoked access."""


class Broker:
    def __init__(self, regions):
        self.document = secrets.token_hex(16)
        self.contexts = {}
        self.keys = {}
        self.package = {}
        self.aliases = {}
        self.sessions = {}
        self.cache = {}
        self.decryptions = 0
        for index, (alias, payload) in enumerate(regions.items()):
            handle = secrets.token_hex(16)
            context = Context(self.document, 1, handle, 0, (0, index * 20, 200, index * 20 + 18))
            key = AESGCM.generate_key(bit_length=256)
            self.aliases[alias] = handle
            self.contexts[handle] = context
            self.keys[handle] = key
            self.package[handle] = seal_region(key, context, payload)

    def issue_session(self, allowed_handles):
        token = secrets.token_hex(32)
        self.sessions[token] = frozenset(allowed_handles)
        return token

    def read(self, token, handles, package):
        grants = self.sessions.get(token, frozenset())
        if not handles or any(handle not in grants or handle not in self.contexts for handle in handles):
            raise Denied("Access denied")
        # Authorize the entire dependency group before consulting the cache or
        # decrypting any part of it. Stage cache updates until every tag passes.
        staged = {}
        view = []
        for handle in handles:
            context = self.contexts[handle]
            encoded = package.get(handle)
            if encoded is None:
                raise Denied("Access denied")
            cache_key = (token, handle, encoded)
            payload = self.cache.get(cache_key)
            if payload is None:
                payload = canonical(open_region(self.keys[handle], context, encoded))
                self.decryptions += 1
                staged[cache_key] = payload
            view.append({"source": asdict(context), "payload": json.loads(payload)})
        self.cache.update(staged)
        return view

    def revoke(self, token):
        self.sessions.pop(token, None)
        self.cache = {key: value for key, value in self.cache.items() if key[0] != token}


def fixture():
    # Independent expectations are asserted in run_experiment below.
    return {
        "title": {"field": "title", "value": "Pressure drop"},
        "value": {"field": "value", "value": 42.7},
        "unit": {"field": "unit", "value": "Pa"},
        "series": {"field": "series", "value": "Connector A"},
        "condition": {"field": "condition", "value": "air speed 2.0 m/s"},
        "price": {"field": "price", "value": "PRICE-CANARY-7821.43"},
        "customer": {"field": "customer", "value": "CUSTOMER-CANARY-ORCHID-7391"},
        "bank": {"field": "bank", "value": "BANK-CANARY-8823"},
    }


def answer(view):
    """A deterministic stand-in for the model consuming an authorized view."""
    fields = {item["payload"]["field"]: item["payload"]["value"] for item in view}
    required = {"title", "value", "unit", "series", "condition"}
    if not required.issubset(fields):
        raise ValueError("Insufficient chart context")
    return {
        "answer": f"{fields['series']}: {fields['title']} is {fields['value']} {fields['unit']} at {fields['condition']}.",
        "evidence": [item["source"] for item in view if item["payload"]["field"] in required],
    }


def worker(view):
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker"],
                            input=canonical(view), capture_output=True, check=True, timeout=10)
    return json.loads(result.stdout)


def run_experiment(report):
    checks = report["checks"]

    def verify(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
        print("PASS", name)

    def rejected(name, error_type, operation):
        try:
            operation()
        except error_type:
            verify(name, True)
            return
        raise AssertionError(name + ": operation unexpectedly succeeded")

    regions = fixture()
    broker = Broker(regions)
    public_names = ("title", "value", "unit", "series", "condition")
    allowed = [broker.aliases[name] for name in public_names]
    supplier = broker.issue_session(allowed)
    owner = broker.issue_session(broker.contexts)
    package = broker.package.copy()

    start = perf_counter()
    full_view = broker.read(owner, list(broker.contexts), package)
    full_answer = worker(full_view)
    full_ms = (perf_counter() - start) * 1000
    start = perf_counter()
    view = broker.read(supplier, allowed, package)
    restricted_answer = worker(view)
    restricted_ms = (perf_counter() - start) * 1000
    expected = "Connector A: Pressure drop is 42.7 Pa at air speed 2.0 m/s."
    verify("full and restricted workers answer the chart correctly",
           full_answer["answer"] == restricted_answer["answer"] == expected)
    verify("evidence retains authorized document version and coordinates",
           len(restricted_answer["evidence"]) == 5 and
           {entry["region"] for entry in restricted_answer["evidence"]} == set(allowed) and
           all(entry["document"] == broker.document and entry["version"] == 1 and
               tuple(entry["bounds"]) == broker.contexts[entry["region"]].bounds
               for entry in restricted_answer["evidence"]))

    for name in ("price", "customer", "bank"):
        rejected("supplier denied " + name, Denied,
                 lambda name=name: broker.read(supplier, [broker.aliases[name]], package))
    rejected("forged session denied", Denied, lambda: broker.read("supplier", allowed, package))
    rejected("unknown region denied", Denied, lambda: broker.read(supplier, ["unknown"], package))
    without_unit = broker.issue_session(handle for handle in allowed if handle != broker.aliases["unit"])
    before = broker.decryptions
    rejected("missing permission for unit denies the entire chart group", Denied,
             lambda: broker.read(without_unit, allowed, package))
    verify("denied group caused zero partial decryptions", broker.decryptions == before)
    incomplete_view = [item for item in view if item["payload"]["field"] != "unit"]
    rejected("worker refuses a chart without its unit", ValueError, lambda: answer(incomplete_view))

    handle = broker.aliases["value"]
    modified = bytearray(base64.b64decode(package[handle]))
    modified[-1] ^= 1
    altered = {**package, handle: base64.b64encode(modified).decode("ascii")}
    rejected("modified ciphertext rejected even after a cached successful read", InvalidTag,
             lambda: broker.read(supplier, allowed, altered))
    swapped = {**package, handle: package[broker.aliases["price"]]}
    rejected("ciphertext moved from a forbidden region rejected", InvalidTag,
             lambda: broker.read(supplier, allowed, swapped))
    context = broker.contexts[handle]
    for field, value in (("document", "another-document"), ("version", 2),
                         ("region", "another-region"), ("page", 1), ("bounds", (1, 2, 3, 4))):
        wrong_context = replace(context, **{field: value})
        rejected("authenticated context rejects wrong " + field, InvalidTag,
                 lambda ctx=wrong_context: open_region(broker.keys[handle], ctx, package[handle]))

    fresh_session = broker.issue_session(allowed)
    cache_before = broker.cache.copy()
    rejected("failed multi-region read rejected", InvalidTag,
             lambda: broker.read(fresh_session, allowed, altered))
    verify("failed multi-region read committed no partial cache entries", broker.cache == cache_before)
    broker.revoke(supplier)
    rejected("revoked session cannot read its cached plaintext", Denied,
             lambda: broker.read(supplier, allowed, package))
    verify("revocation cleared the session cache", all(key[0] != supplier for key in broker.cache))
    replacement = broker.issue_session(allowed)
    replayed = broker.read(replacement, allowed, package)
    supplier_cache = [json.loads(value) for key, value in broker.cache.items() if key[0] == replacement]
    visible = canonical({"package": package, "view": replayed, "answer": restricted_answer, "cache": supplier_cache})
    canaries = [regions[name]["value"] for name in ("price", "customer", "bank")]
    verify("public package and supplier artifacts contain no protected canary strings",
           all(canary.encode() not in visible for canary in canaries))
    verify("public manifest contains only opaque handles and equally sized encrypted packets",
           all(len(name) == 32 and set(name) <= set("0123456789abcdef") for name in package) and
           {len(base64.b64decode(packet)) for packet in package.values()} == {PADDED_BYTES + 28})

    # Callers own their views. Editing one must never modify authenticated cache data.
    value_entry = next(item for item in replayed if item["source"]["region"] == handle)
    value_entry["payload"]["value"] = -1
    reads_before = broker.decryptions
    restored = broker.read(replacement, [handle], package)
    verify("caller mutation cannot alter a later cached answer",
           restored[0]["payload"]["value"] == 42.7 and broker.decryptions == reads_before)

    # Exhaust the disclosure choices for this fixture using the same answer function
    # as the subprocess. Check exact answers, refusal, and broker authorization.
    subset_count = successful = 0
    required = set(allowed)
    for size in range(len(regions) + 1):
        for subset in combinations(broker.contexts, size):
            subset_count += 1
            selection = broker.read(owner, subset, package) if subset else []
            try:
                result = answer(selection)
            except ValueError as error:
                if str(error) != "Insufficient chart context" or required.issubset(subset):
                    raise
            else:
                if result["answer"] != expected or not required.issubset(subset):
                    raise AssertionError("Incorrect answer for disclosure subset")
                successful += 1
            try:
                broker.read(replacement, subset, package)
            except Denied:
                if subset and set(subset) <= required:
                    raise AssertionError("Authorized subset denied")
            else:
                if not subset or not set(subset) <= required:
                    raise AssertionError("Unauthorized subset released")
    verify("all 256 subsets follow the disclosure and answer rules",
           subset_count == 256 and successful == 8)
    report["subset_trials"] = {"tested": subset_count, "sufficient": successful}

    full_bytes, restricted_bytes = len(canonical(full_view)), len(canonical(view))
    report.update({
        "answer": restricted_answer["answer"],
        "regions": {"total": len(regions), "disclosed": len(view)},
        "worker_input_bytes": {"full": full_bytes, "restricted": restricted_bytes},
        "input_reduction_percent": round(100 * (1 - restricted_bytes / full_bytes), 2),
        "elapsed_ms_including_worker_process": {"full": round(full_ms, 3), "restricted": round(restricted_ms, 3)},
        "limits": ["Synthetic presegmented regions and scripted worker",
                   "Trusted broker and in-process session issuer; no deployed authentication or key service",
                   "Region count, ciphertext volume, and access timing remain observable",
                   "The worker process shares the host and is not sandboxed",
                   "No live OCR, model, or Godot integration in this encryption boundary test",
                   "Plaintext already released cannot be revoked; version binding alone does not prevent rollback"],
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("results/result.json"))
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(answer(json.load(sys.stdin))))
        return 0
    report = {"status": "FAIL", "checks": []}
    exit_code = 0
    try:
        run_experiment(report)
        report["status"] = "PASS"
    except Exception as error:
        report["error"] = str(error)
        report["traceback"] = traceback.format_exc()
        traceback.print_exc()
        exit_code = 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
