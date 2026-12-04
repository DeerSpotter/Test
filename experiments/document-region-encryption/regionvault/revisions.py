"""Trusted operator helpers for explicitly reviewed v3 records.

Callers supply fresh grants independently for each archive. These functions
never infer permission from a matching feature, alias or cached result.
"""

from decimal import Decimal
import re

from .store import Denied


class ReviewRequired(ValueError):
    """The approved evidence cannot establish an unambiguous comparison."""


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ReviewRequired("Missing reviewed text")
    return value


def _number(value):
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", _text(value)):
        raise ReviewRequired("Ambiguous numeric representation")
    return Decimal(value)


def _reviewed(store):
    if store.version != 3:
        raise ReviewRequired("A reviewed archive is required")


def approved_text(store, handles, grants):
    """Release only explicitly requested, independently approved text fields.

    The operator must approve each scalar as safe for standalone disclosure.
    Reject dependent records rather than stripping required context.
    """
    _reviewed(store)
    requested = tuple(dict.fromkeys(handles))
    required = store.authorized(requested, grants)
    if any(store.dependencies[h] for h in required):
        raise Denied("Standalone disclosure unavailable")
    fields = store.read_group(requested, grants)
    if any(fields[h].get("standalone_approved") is not True for h in requested):
        raise Denied("Standalone disclosure unavailable")
    return [_text(fields[h]["value"]) for h in requested]


IDENTITY = ("part", "sheet", "view", "feature")
CONTEXT = ("label", "unit", "condition", "lower_offset", "upper_offset")


def _index(store, fields):
    result = {}
    for handle, field in fields.items():
        if field.get("kind") != "measurement":
            raise ReviewRequired("Unexpected root type")
        identity = tuple(_text(field.get(k)) for k in IDENTITY)
        if identity in result:
            raise ReviewRequired("Duplicate feature identity")
        context = {}
        evidence = []
        for dep, item in field["_context"].items():
            role = item.get("role")
            if role not in CONTEXT or role in context or store.dependencies[dep]:
                raise ReviewRequired("Review dependency roles and nesting")
            context[role] = _text(item.get("value"))
            evidence.append(dict(role=role, region=dep, page=item["page"], bounds=item["bounds"]))
        if set(context) != set(CONTEXT):
            raise ReviewRequired("Incomplete measurement context")
        nominal = _text(field.get("value"))
        _number(nominal)
        if _number(context["lower_offset"]) > _number(context["upper_offset"]):
            raise ReviewRequired("Reversed tolerance limits")
        result[identity] = dict(
            document=store.document,
            revision=store.revision,
            region=handle,
            page=field["page"],
            bounds=field["bounds"],
            nominal=nominal,
            context=context,
            evidence=evidence,
        )
    return result


def _read(store, handles, grants):
    group = store.read_group(handles, grants)
    return _index(
        store,
        {h: dict(group[h], _context={d: group[d] for d in store.dependencies[h]}) for h in handles},
    )


def compare(old, new, old_handles, new_handles, old_grants, new_grants):
    """Compare selected features only. Return no partial answer on denial."""
    before, after = tuple(old_handles), tuple(new_handles)
    for store, handles, grants in ((old, before, old_grants), (new, after, new_grants)):
        _reviewed(store)
        store.authorized(handles, grants)
    if old.revision == new.revision:
        raise ReviewRequired("Select distinct revisions")
    left = _read(old, before, old_grants)
    right = _read(new, after, new_grants)
    if left.keys() != right.keys():
        raise ReviewRequired("Unmatched selections require review")
    output = []
    for identity in sorted(left):
        a, b = left[identity], right[identity]
        changes = []
        for name in ("label", "unit", "condition"):
            if a["context"][name] != b["context"][name]:
                changes.append(name)
        for name in ("nominal", "lower_offset", "upper_offset"):
            x, y = (r[name] if name == "nominal" else r["context"][name] for r in (a, b))
            if _number(x) != _number(y):
                changes.append(name)
            elif x != y:
                changes.append(name + "_representation")
        if a["page"] != b["page"]:
            changes.append("page")
        delta = [y - x for x, y in zip(a["bounds"], b["bounds"], strict=True)]
        if any(delta):
            changes.append("translation" if delta[:2] == delta[2:] else "bounds")
        output.append(
            dict(
                identity=dict(zip(IDENTITY, identity)),
                before=a,
                after=b,
                changes=changes,
                bounds_delta=delta,
                review_context=any(k in changes for k in ("unit", "condition", "label")),
            )
        )
    return output
