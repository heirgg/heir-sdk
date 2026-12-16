"""Preflight a server-side Heir integration. A network read requires --live."""
import argparse
import http.client
import json
import os
import re
import sys

HOST = "api.heir.gg"


def check(env, live=False, connect=http.client.HTTPSConnection):
    key = env.get("HEIR_API_KEY", "").strip()
    league = env.get("HEIR_LEAGUE", "").strip()
    if not re.fullmatch(r"heir_sk_[a-zA-Z0-9_-]{43}", key):
        return 2, "Set HEIR_API_KEY to the complete League key in your server environment."
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", league):
        return 2, "Set HEIR_LEAGUE to the League vanity name or ID."
    if not live:
        return 0, "Local format check passed. Use --live to verify access."
    # Pin the origin and never follow redirects, print credentials or display response bodies.
    connection = connect(HOST, timeout=10)
    try:
        connection.request("GET", f"/public/v1/leagues/{league}/config",
                           headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
        response = connection.getresponse()
        if response.status == 200:
            data = json.loads(response.read(2_000_000))
            if isinstance(data, dict) and data.get("id") and data.get("name"):
                return 0, "League configuration read succeeded. Verify any additional permissions separately."
            return 1, "Unexpected configuration response."
        return 1, {
            401: "401 — check the key and its expiration or revocation status.",
            403: "403 — check that the League issued this key.",
            404: "404 — check the League name, ID and availability.",
            429: "429 — rate limited. Wait before trying again.",
        }.get(response.status, f"HTTP {response.status} — access could not be verified.")
    except (OSError, http.client.HTTPException, ValueError):
        return 1, "Could not verify the League configuration response."
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Make one authenticated GET to api.heir.gg")
    status, message = check(os.environ, parser.parse_args().live)
    print(message, file=sys.stderr if status else sys.stdout)
    sys.exit(status)
