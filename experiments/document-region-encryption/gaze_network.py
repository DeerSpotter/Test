"""Loopback experiment only. No transport security or identity authentication."""

import asyncio as a, random, hashlib, json, math, os, platform, statistics, struct, sys, time, zlib
from collections import Counter
import fitz, cryptography
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

N = int(os.environ.get("RV_USERS", "2048"))
PAGES = 192
U = struct.Struct("!I")


def xor(x, y):
    return bytes(i ^ j for i, j in zip(x, y, strict=True))


def digest(x):
    return hashlib.sha256(x).digest()


def require(ok):
    if not ok:
        raise RuntimeError("verification failed")


def corpus(source, kind):
    pdf = fitz.open()
    for p in range(PAGES):
        page = pdf.new_page(width=1024, height=1024)
        if kind == "drawing":
            page.show_pdf_page(page.rect, source, p % len(source))
        else:
            shape = page.new_shape()
            for y in range(8):
                for x in range(8):
                    for j in range(7):
                        shape.insert_text(
                            (128 * x + 4, 128 * y + 19 + j * 15),
                            f"ROW {p}-{y}-{x}-{j}   {(p+7)*(j+x+y+1):08d}",
                            fontsize=7,
                        )
            shape.commit()
        page.insert_text((5, 10), f"Sheet {p}", fontsize=8)
    blob = pdf.tobytes(garbage=1, deflate=True)
    pdf.close()
    keys = []
    records = []
    truths = []
    with fitz.open(stream=blob, filetype="pdf") as doc:
        for page in doc:
            pixels = page.get_pixmap(colorspace=fitz.csGRAY).samples
            for y in range(8):
                for x in range(8):
                    raw = b"".join(
                        pixels[row * 1024 + x * 128 : row * 1024 + x * 128 + 128]
                        for row in range(y * 128, y * 128 + 128)
                    )
                    require(len(raw) == 16384)
                    key = os.urandom(32)
                    nonce = os.urandom(12)
                    records.append(
                        nonce
                        + AESGCM(key).encrypt(
                            nonce, zlib.compress(raw, 1), kind.encode() + U.pack(len(keys))
                        )
                    )
                    keys.append(key)
                    truths.append(digest(raw))
    return (
        keys,
        records,
        truths,
        dict(
            pdf_bytes=len(blob),
            raster_bytes=len(keys) * 16384,
            encrypted_bytes=sum(map(len, records)),
        ),
    )


def lo():
    return int(next(s for s in open("/proc/net/dev") if "lo:" in s).split()[9])


def frame(b):
    return U.pack(len(b)) + b


async def read(r):
    return await r.readexactly(U.unpack(await r.readexactly(4))[0])


def start(u):
    return (u % (PAGES // 8)) * 512


async def bench(kind, data, mode, limit, trace=None, predict=False, dwell=0.05):
    waits = []
    counts = Counter()
    keys, records, truths, _ = data
    split = mode.startswith("split")
    demand = mode == "split_demand"
    first_views = []
    pairs = {}
    shares = {}
    denied = set()
    traffic = Counter()
    lat = []
    sessions = []
    checks = 0

    viewed = set()
    failures = []
    measuring = True

    def serve(role, u, ids):
        if u >= N or u in denied or any(not start(u) <= i < start(u) + 512 for i in ids):
            return b"D"
        if demand and role in ("setup", "authority"):
            # Simulate a trusted issuer. Either request can arrive first.
            selected = []
            for i in ids:
                if measuring:
                    counts[role + "_issued"] += 1
                    if (u, i) not in viewed:
                        counts[role + "_early"] += 1
                if (u, i) not in pairs:
                    pad = os.urandom(32)
                    pairs[u, i] = (pad, xor(pad, keys[i]))
                selected.append(pairs[u, i][int(role == "authority")])
            return b"Y" + b"".join(selected)
        if role == "setup":
            if ids or u in shares:
                return b"D"
            pads = os.urandom(512 * 32)
            shares[u] = xor(pads, b"".join(keys[start(u) : start(u) + 512]))
            return b"Y" + pads
        if role == "store":
            return b"Y" + b"".join(frame(records[i]) for i in ids)
        if split and u not in shares:
            return b"D"
        return b"Y" + b"".join(
            shares[u][(i - start(u)) * 32 : (i - start(u) + 1) * 32] if split else keys[i]
            for i in ids
        )

    async def handler(role, r, w):
        try:
            while True:
                command = await r.readexactly(1)
                if command == b"X":
                    w.write(b"X")
                    await w.drain()
                    break
                if command != b"Q":
                    raise ValueError(f"Unexpected {role} frame {command!r}")
                msg = await read(r)
                u, *ids = struct.unpack("!%dI" % (len(msg) // 4), msg)
                w.write(frame(serve(role, u, ids)))
                await w.drain()
        except Exception as exc:
            failures.append(exc)
        finally:
            w.close()
            await w.wait_closed()

    servers = {}
    for role in ["store", "authority"] + (["setup"] if split else []):
        servers[role] = await a.start_server(
            lambda r, w, k=role: handler(k, r, w), "127.0.0.1", 0, backlog=4096
        )
    gate = a.Semaphore(limit)

    async def user(u, probe=False):
        nonlocal checks
        async with gate:
            t = time.perf_counter()
            sockets = {}
            stale = []

            async def ask(role, ids):
                if role not in sockets:
                    sockets[role] = await a.open_connection(
                        *servers["store" if role == "background" else role].sockets[0].getsockname()
                    )
                r, w = sockets[role]
                msg = b"Q" + frame(b"".join(U.pack(i) for i in [u, *ids]))
                w.write(msg)
                await w.drain()
                try:
                    reply = await read(r)
                except a.CancelledError:
                    w.close()
                    sockets.pop(role, None)
                    raise
                if not probe:
                    traffic[role] += len(msg) + 4 + len(reply)
                return reply

            try:
                if probe:
                    bad = (start(u) + 512) % (64 * PAGES)
                    require(await ask("authority", [bad]) == b"D")
                    require((await ask("authority", [start(u)]))[:1] == b"Y")
                    denied.add(u)
                    require(await ask("authority", [start(u)]) == b"D")
                    return
                pads = b""
                if split and not demand:
                    response = await ask("setup", [])
                    require(response[:1] == b"Y" and len(response) == 16385)
                    pads = response[1:]
                base = start(u) + 64 * ((u // 24) % 8)
                cache = {}

                cipher_cache = {}

                async def get_ciphertexts(ids, background=False):
                    missing = [i for i in ids if i not in cipher_cache]
                    if missing:
                        blocks = await ask("background" if background else "store", missing)
                        require(blocks[:1] == b"Y")
                        pos = 1
                        for i in missing:
                            n = U.unpack_from(blocks, pos)[0]
                            pos += 4
                            cipher_cache[i] = blocks[pos : pos + n]
                            pos += n
                        require(pos == len(blocks))
                    return [cipher_cache[i] for i in ids]

                async def fetch_cipher(ids):
                    if ids:
                        await get_ciphertexts(ids, True)
                        counts["speculative_cipher_bytes"] += sum(
                            map(len, (cipher_cache[i] for i in ids))
                        )

                async def fetch(ids, ciphertext_only=False):
                    nonlocal pads, checks
                    if ids:
                        if ciphertext_only:
                            await fetch_cipher(ids)
                            return
                        requests = [get_ciphertexts(ids), ask("authority", ids)]
                        if demand:
                            requests.append(ask("setup", ids))
                        cipher_records, parts, *extra = await a.gather(*requests)
                        if demand:
                            require(extra[0][:1] == b"Y" and len(extra[0]) == 1 + 32 * len(ids))
                            pads = extra[0][1:]
                        require(parts[:1] == b"Y" and len(parts) == 1 + 32 * len(ids))
                        for j, i in enumerate(ids):
                            b = cipher_records[j]
                            key = parts[1 + j * 32 : 33 + j * 32]
                            offset = (j if demand else i - start(u)) * 32
                            if split:
                                key = xor(key, pads[offset : offset + 32])
                            raw = zlib.decompress(
                                AESGCM(key).decrypt(b[:12], b[12:], kind.encode() + U.pack(i))
                            )
                            require(digest(raw) == truths[i])
                            checks += 1
                            cache[i] = raw

                seen = set()
                pending = None
                pending_ids = set()
                previous = None
                prior_delta = None
                consistent_moves = 0
                x0, y0 = u % 4, (u // 5) % 5
                path = [(x0 + n, y0) for n in range(4)]
                if trace == "divergent":
                    if u % 2:
                        path[3] = (x0 + 2, y0 + 1)
                    else:
                        path[3] = (x0 + 3, y0)
                if trace == "turn_jump":
                    path[2] = (x0 + 1, y0 + 1 if y0 < 6 else y0 - 1)
                    path[3] = (6 - x0, 6 - y0)

                def view(x, y):
                    origin = base + 8 * y + x
                    return {origin, origin + 1, origin + 8, origin + 9}

                begin = time.perf_counter()
                for step, (x, y) in enumerate(path):
                    if not trace:
                        begin = time.perf_counter()
                    gaze = view(x, y)
                    seen.update(gaze)
                    viewed.update((u, i) for i in gaze)
                    if pending is not None:
                        if predict == "ciphertext" and not pending_ids.issubset(gaze):
                            # Foreground has its own socket. Account for late bytes at teardown.
                            counts["stale_complete" if pending.done() else "stale_inflight"] += 1
                            stale.append(pending)
                        else:
                            await pending
                        pending = None
                        pending_ids.clear()
                    wanted = set(range(base, base + 64)) if mode == "split_page" else gaze
                    await fetch(sorted(wanted - cache.keys()))
                    require(gaze <= cache.keys())
                    if step == 0:
                        first_views.append((time.perf_counter() - t) * 1000)
                    lat.append((time.perf_counter() - begin) * 1000)
                    if trace and step:
                        waits.append((time.perf_counter() - begin) * 1000)
                    if trace and step < 3:
                        if previous is not None:
                            dx, dy = x - previous[0], y - previous[1]
                            if (dx, dy) == prior_delta:
                                consistent_moves += 1
                            else:
                                consistent_moves = 1
                            nx, ny = x + dx, y + dy
                            ids = (
                                sorted(view(nx, ny) - cache.keys())
                                if 0 <= nx <= 6 and 0 <= ny <= 6
                                else []
                            )
                            if predict is True and ids:
                                counts["prefetched"] += len(ids)
                                pending_ids = set(ids)
                                pending = a.create_task(fetch(ids))
                            elif predict == "ciphertext" and consistent_moves >= 2 and ids:
                                counts["prefetched"] += len(ids)
                                pending_ids = set(ids)
                                pending = a.create_task(fetch(ids, ciphertext_only=True))
                            prior_delta = (dx, dy)
                        previous = (x, y)
                        deadline = time.perf_counter() + dwell
                        await a.sleep(dwell)
                        begin = deadline
                sessions.append((time.perf_counter() - t) * 1000)
                if stale:
                    await a.gather(*stale)
                counts["unused"] += len(cache.keys() - seen)
                counts["unused_cipher_bytes"] += sum(
                    len(cipher_cache[i]) for i in cipher_cache.keys() - seen
                )
                counts["needed"] += len(seen)
            finally:
                for r, w in sockets.values():
                    w.write(b"X")
                    await w.drain()
                    require(await r.readexactly(1) == b"X")
                    w.close()
                    await w.wait_closed()

    try:
        before = lo()
        t = time.perf_counter()
        await a.gather(*(user(i) for i in range(N)))
        elapsed = time.perf_counter() - t
        wire = lo() - before
        if demand:
            require(len(pairs) == checks)
        measuring = False
        if demand and trace:
            require(counts["setup_issued"] == counts["authority_issued"] == checks)
            if predict is not True and (
                counts["setup_early"] or counts["authority_early"] or counts["unused"]
            ):
                raise RuntimeError(f"Unexpected disclosure: {counts}")
        await user(0, True)
        if failures:
            raise ExceptionGroup("TCP handler failures", failures)
        require(len(sessions) == N)
        if trace:
            require(len(waits) == 3 * N and checks == counts["needed"] + counts["unused"])
        else:
            require(checks == N * (64 if mode == "split_page" else 10))
        return dict(
            trace=trace,
            predict=predict,
            dwell_ms=dwell * 1000 if trace else 0,
            prefetched=counts["prefetched"],
            speculative_cipher_bytes=counts["speculative_cipher_bytes"],
            issuer_counts=(
                {
                    k: counts[k]
                    for k in ("setup_issued", "authority_issued", "setup_early", "authority_early")
                }
                if demand and trace
                else None
            ),
            stale_completed=counts["stale_complete"],
            stale_inflight=counts["stale_inflight"],
            unviewed_plaintext_decryptions=counts["unused"],
            unused_ciphertext_bytes=counts["unused_cipher_bytes"],
            median_wait_ms=statistics.median(waits) if waits else None,
            p95_wait_ms=sorted(waits)[math.ceil(0.95 * len(waits)) - 1] if waits else None,
            mode=mode,
            concurrency=limit,
            users=N,
            seconds=elapsed,
            users_s=N / elapsed,
            loopback_tx=wire,
            application_bytes=dict(traffic),
            verified_tiles=checks,
            denials_checked=2,
            median_step_ms=statistics.median(lat),
            median_first_view_ms=statistics.median(first_views),
            median_session_ms=statistics.median(sessions),
            p95_session_ms=sorted(sessions)[math.ceil(0.95 * N) - 1],
        )
    finally:
        for s in servers.values():
            s.close()
            await s.wait_closed()


async def main():
    report = dict(
        python=platform.python_version(),
        fitz=fitz.VersionBind,
        crypto=cryptography.__version__,
        pages_each=PAGES,
        source_sha256=digest(open(sys.argv[1], "rb").read()).hex(),
        documents={},
    )
    with fitz.open(sys.argv[1]) as src:
        for kind in ["drawing", "ledger"]:
            data = corpus(src, kind)
            d = report["documents"][kind] = dict(**data[-1], runs=[])
            if "--replicates" in sys.argv[2:]:
                reps = int(sys.argv[sys.argv.index("--replicates") + 1])
                limit = int(os.environ.get("RV_CONCURRENCY", "128"))
                if min(limit, N, reps) < 1:
                    raise ValueError("Positive concurrency, users and repeats required")
                rng = random.Random(20261204)
                from itertools import permutations

                traces = ["straight", "turn_jump", "divergent"]
                orders = {}
                for replicate in range(reps):
                    rng.shuffle(traces)
                    order = []
                    for trace in traces:
                        if replicate % 6 == 0:
                            orders[trace] = list(permutations((False, True, "ciphertext")))
                            rng.shuffle(orders[trace])
                        order.extend((trace, m) for m in orders[trace][replicate % 6])
                    for trace, mode in order:
                        result = await bench(kind, data, "split_demand", min(limit, N), trace, mode)
                        result["replicate"] = replicate + 1
                        result["position"] = order.index((trace, mode)) + 1
                        d["runs"].append(result)
                        print(
                            kind,
                            replicate + 1,
                            trace,
                            mode,
                            result["median_wait_ms"],
                            file=sys.stderr,
                            flush=True,
                        )
                continue
            if "--predict" in sys.argv[2:]:
                for limit in (32, 2048):
                    for trace in ("straight", "turn_jump", "divergent"):
                        for predict in (False, True, "ciphertext"):
                            result = await bench(kind, data, "split_demand", limit, trace, predict)
                            d["runs"].append(result)
                            print(
                                kind,
                                limit,
                                trace,
                                predict,
                                result["median_wait_ms"],
                                file=sys.stderr,
                                flush=True,
                            )
                continue
            for limit in [32, 256, 2048]:
                for mode in [
                    "online_gaze",
                    "split_gaze",
                    "split_demand" if "--demand" in sys.argv[2:] else "split_page",
                ]:
                    result = await bench(kind, data, mode, limit)
                    d["runs"].append(result)
                    print(kind, mode, limit, result["seconds"], file=sys.stderr, flush=True)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    a.run(main())
