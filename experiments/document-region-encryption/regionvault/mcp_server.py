"""One trusted operator-configured grant file per stdio client process."""
import argparse
from contextlib import closing
import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from .store import Store, Denied


def create_server(store, policy_path):
    server = FastMCP("RegionVault")

    def grants():
        policy = json.loads(policy_path.read_text())
        if policy["archive"] != store.archive or policy["revision"] != store.revision:
            raise Denied("Policy mismatch")
        allowed = policy["allow"]
        if not isinstance(allowed, list) or not all(isinstance(h, str) for h in allowed):
            raise Denied("Invalid policy")
        return set(allowed)

    @server.tool()
    def list_authorized_regions() -> dict:
        """List readable handles and aliases for this client."""
        allowed = grants()
        regions = []
        for handle in store.handles:
            if handle not in allowed:
                continue
            try:
                store.authorized([handle], allowed)
            except Denied:
                continue
            regions.append(dict(region_id=handle, alias=store.aliases.get(handle, "region")))
        return {"regions": regions}

    @server.tool()
    def read_region_group(region_ids: list[str]) -> dict:
        """Read all requested regions and required context, keyed by unique handle."""
        try:
            return {"status": "ok", "regions": store.read_group(region_ids, grants())}
        except Denied:
            return {"status": "denied"}

    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--policy", type=Path, required=True)
    args = parser.parse_args()
    with closing(Store(args.archive, args.key.read_bytes(), args.id, args.revision)) as store:
        create_server(store, args.policy).run(transport="stdio")


if __name__ == "__main__":
    main()
