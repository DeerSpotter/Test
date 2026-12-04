"""Import explicitly reviewed fields. Source IDs are local to the import document."""
from graphlib import TopologicalSorter
from math import isfinite
from pathlib import Path

from .store import build


def build_reviewed(path, master, digest, revision, records):
    fields = list(records)
    indices = {}
    dependencies = {}
    for index, field in enumerate(fields):
        name = field["id"]
        if not isinstance(name, str) or not name or name in indices:
            raise ValueError("Each field needs a unique nonempty ID")
        if not isinstance(field["alias"], str) or not field["alias"] or "value" not in field:
            raise ValueError("Missing field alias or value")
        bounds = field["bounds"]
        if (type(field["page"]) is not int or field["page"] < 0 or len(bounds) != 4
                or not all(isfinite(v) for v in bounds)
                or bounds[0] >= bounds[2] or bounds[1] >= bounds[3]):
            raise ValueError("Invalid field coordinates")
        indices[name] = index
        deps = field.get("depends_on", [])
        if not isinstance(deps, list) or len(set(deps)) != len(deps):
            raise ValueError("Expected distinct dependency IDs")
        dependencies[name] = deps
    order = tuple(TopologicalSorter(dependencies).static_order())
    if set(order) != set(indices):
        raise ValueError("Unknown dependency")
    graph = [[indices[d] for d in dependencies[f["id"]]] for f in fields]
    return build(Path(path), master, digest, revision, fields, version=3, graph=graph)
