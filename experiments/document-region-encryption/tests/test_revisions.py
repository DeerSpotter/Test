"""Synthetic reviewed drawings and a deterministic state-sensitive decoder fixture."""

from contextlib import ExitStack, closing
from hashlib import sha256
import pytest
from regionvault import Store, Denied, build_reviewed
from regionvault.revisions import compare, approved_text, ReviewRequired
from regionvault.section_cache import SectionCache


def test_decoder_state_and_replay():
    calls = []

    def decode(section, state, offset, external):
        calls.append(offset)
        return state + section + external, state + b"!"

    cache = SectionCache(decode, "fixture-1", capacity=2)
    args = (b"same", b"A", 10, b"metric")
    assert cache.read(*args) == cache.read(*args) == (b"Asamemetric", b"A!")
    assert len(calls) == 1
    assert cache.read(b"same", b"B", 10, b"metric")[1] == b"B!"
    cache.read(b"same", b"A", 11, b"metric")
    cache.read(b"same", b"A", 11, b"imperial")
    cache.read(*args)
    cache.read(*args, bypass=True)
    assert calls == [10, 10, 11, 11, 10, 10]


@pytest.fixture
def drawing(tmp_path):
    with ExitStack() as stack:

        def make(
            rev, dx=0, nominal="2.50", upper="+0.05", unit="mm", duplicate=False, condition="dry"
        ):
            fields = [
                dict(id=k, role=k, value=v)
                for k, v in dict(
                    label="Width",
                    unit=unit,
                    condition=condition,
                    lower_offset="-0.05",
                    upper_offset=upper,
                ).items()
            ]
            root = dict(
                id="local-" + rev,
                kind="measurement",
                part="P1",
                sheet="S1",
                view="top",
                feature="D1",
                value=nominal,
                depends_on=[f["id"] for f in fields],
            )
            fields.insert(0, root)
            if duplicate:
                fields.insert(1, dict(root, id="duplicate"))
            fields.extend(
                [
                    dict(id="title", value="Assembly", standalone_approved=True),
                    dict(id="bom", value="Washer", standalone_approved=True),
                    dict(id="private", value="PRIVATE-GEOMETRY"),
                ]
            )
            for i, f in enumerate(fields):
                x = dx if i == 0 else 0
                f.update(
                    alias=f["id"],
                    page=int(f.get("role") == "condition"),
                    bounds=[x, i, x + 10, i + 1],
                )
            path = tmp_path / rev
            receipt = build_reviewed(path, bytes(32), sha256(rev.encode()).hexdigest(), rev, fields)
            return stack.enter_context(closing(Store(path, bytes(32), receipt["archive"], rev)))

        yield make


@pytest.mark.parametrize(
    "opts,expected",
    [
        ({}, []),
        ({"dx": 4}, ["translation"]),
        ({"upper": "+0.02"}, ["upper_offset"]),
        ({"nominal": "2.500"}, ["nominal_representation"]),
        ({"nominal": "2.55"}, ["nominal"]),
        ({"unit": "in"}, ["unit"]),
        ({"condition": "wet"}, ["condition"]),
    ],
)
def test_revision(drawing, opts, expected):
    a, b = drawing("A"), drawing("B", **opts)
    result = compare(a, b, a.handles[:1], b.handles[:1], set(a.handles), set(b.handles))
    assert result[0]["changes"] == expected
    assert "PRIVATE-GEOMETRY" not in str(result)
    assert result[0]["after"]["revision"] == "B"


def test_denial_and_ambiguity(drawing):
    a, b = drawing("A"), drawing("B", duplicate=True)
    grants = set(b.handles)
    with pytest.raises(ReviewRequired):
        compare(a, b, a.handles[:1], b.handles[:2], set(a.handles), grants)
    grants.remove(b.handles[4])
    with pytest.raises(Denied):
        compare(a, b, a.handles[:1], b.handles[:1], set(a.handles), grants)
    title, bom, private = a.handles[-3:]
    assert approved_text(a, [title, bom], {title, bom}) == ["Assembly", "Washer"]
    with pytest.raises(Denied):
        approved_text(a, [title, bom], {title})
    with pytest.raises(Denied):
        approved_text(a, [private], {private})
