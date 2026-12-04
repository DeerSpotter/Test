import asyncio
from contextlib import closing
import json
import sqlite3
import sys

import pytest
from cryptography.hazmat.primitives.keywrap import InvalidUnwrap
from regionvault import Store, Denied, build_reviewed, create_key


@pytest.fixture
def archive(tmp_path):
    key = tmp_path / "key"
    create_key(key)
    records = [
        dict(id="value", value="42.7", depends_on=["unit"]),
        dict(id="unit", value="Pa", depends_on=["title"]),
        dict(id="title", value="Pressure"),
        dict(id="private", value="PRIVATE-CANARY"),
    ]
    for i, field in enumerate(records):
        field.update(alias="repeated", page=0, bounds=[0, i, 100, i+1])
    path = tmp_path / "archive"
    receipt = build_reviewed(path, key.read_bytes(), "document", "B", records)
    return path, key, receipt["archive"], records


def test_group_roundtrip_and_revocation(archive):
    path, key, identity, _ = archive
    with closing(Store(path, key.read_bytes(), identity, "B")) as store:
        value, unit, title, private = store.handles
        allowed = {value, unit, title}
        result = store.read_group([value], allowed)
        assert [result[h]["value"] for h in (value, unit, title)] == ["42.7", "Pa", "Pressure"]
        with pytest.raises(Denied):
            store.read_group([value, private], allowed)
        allowed.remove(title)
        with pytest.raises(Denied):
            store.read_group([value], allowed)


def test_archive_identity_and_publish_once(archive):
    path, key, identity, records = archive
    with pytest.raises(FileExistsError):
        build_reviewed(path, key.read_bytes(), "document", "B", records)
    with pytest.raises(Denied):
        Store(path, key.read_bytes(), identity, "A")
    with pytest.raises(InvalidUnwrap):
        Store(path, bytes(32), identity, "B")


def test_incomplete_manifest(archive):
    path, key, identity, _ = archive
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM records WHERE handle=1")
    with pytest.raises(ValueError, match="region set"):
        Store(path, key.read_bytes(), identity, "B")


def test_invalid_graph(archive):
    path, key, _, records = archive
    for deps in (["missing"], ["value"]):
        records[2]["depends_on"] = deps
        with pytest.raises(ValueError):
            build_reviewed(path.with_suffix(".new"), key.read_bytes(), "doc", "B", records)


def test_stdio(archive):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    path, key, identity, _ = archive
    with closing(Store(path, key.read_bytes(), identity, "B")) as store:
        value, unit, title, private = store.handles
    policy = path.with_suffix(".json")
    def grant(handles):
        policy.write_text(json.dumps(dict(archive=identity, revision="B", allow=handles)))
    grant([value, unit, title])
    params = StdioServerParameters(command=sys.executable, args=[
        "-m", "regionvault.mcp_server", "--archive", str(path), "--key", str(key),
        "--id", identity, "--revision", "B", "--policy", str(policy)])

    async def call():
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                async def invoke(name, **args):
                    result = await session.call_tool(name, args)
                    assert not result.isError
                    return json.loads(result.content[0].text)
                listing = await invoke("list_authorized_regions")
                assert len(listing["regions"]) == 3
                result = await invoke("read_region_group", region_ids=[value])
                assert set(result["regions"]) == {value, unit, title}
                assert "PRIVATE-CANARY" not in str(result)
                assert await invoke("read_region_group", region_ids=[private, value]) == {"status":"denied"}
                grant([])
                assert await invoke("read_region_group", region_ids=[value]) == {"status":"denied"}
    asyncio.run(call())


def test_pdf_cli(tmp_path):
    import fitz
    import subprocess

    pdf = tmp_path / "source.pdf"
    with fitz.open() as doc:
        page = doc.new_page()
        for i, text in enumerate(["Alpha", "Bravo", "Delta", "42.7 Pa"]):
            page.insert_text((40, 50+i*80), text)
        doc.save(pdf)
    key = tmp_path / "operator.key"
    db = tmp_path / "archive"
    draft = tmp_path / "review.json"

    def cli(*args):
        return subprocess.check_output([sys.executable, "-m", "regionvault.cli", *args], text=True)

    cli("key", key)
    review = json.loads(cli("draft", pdf))
    assert review["fields"][-1]["alias"] == "measurement_candidate"
    review["fields"][-1]["depends_on"] = [f["id"] for f in review["fields"][:3]]
    draft.write_text(json.dumps(review))
    receipt = json.loads(cli("reviewed", key, "--pdf", pdf, "--fields", draft,
                             "--out", db, "--revision", "B"))
    inventory = json.loads(cli("inventory", key, "--archive", db, "--id", receipt["archive"],
                               "--revision", "B"))
    with closing(Store(db, key.read_bytes(), receipt["archive"], "B")) as store:
        records = store.read_group([inventory[-1]["handle"]], set(store.handles))
        assert sorted(r["value"] for r in records.values()) == ["42.7 Pa", "Alpha", "Bravo", "Delta"]
