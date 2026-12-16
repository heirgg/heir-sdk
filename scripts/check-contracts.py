#!/usr/bin/env python3
"""Ensure the shared consumer fixtures exercise every documented operation."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def check(root=ROOT):
    operations = {}
    shared = None
    for name in ("public-openapi.json", "stat-submission-openapi.json"):
        document = json.loads((root / "spec" / name).read_text())
        # Go and Python import one copy of the shared gamemode discovery type.
        rules = document["components"]["schemas"]["GamemodeScoringRules"]
        if shared is not None and rules != shared:
            raise ValueError("GamemodeScoringRules differs between public and stats discovery.")
        shared = rules
        for path, methods in document["paths"].items():
            for method, operation in methods.items():
                if method not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                    continue
                identifier = operation["operationId"]
                if operation.get("security") != [{"developerKey": []}] or "401" not in operation["responses"]:
                    raise ValueError(f"Missing League key requirement or 401 response for {identifier}")
                if identifier in operations:
                    raise ValueError(f"Duplicate operationId in specs: {identifier}")
                operations[identifier] = (method.upper(), path)
    cases = json.loads((root / "tests" / "contracts.json").read_text())["cases"]
    identifiers = [case["operationId"] for case in cases]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate contract fixture operationId")
    if set(identifiers) != set(operations):
        raise ValueError(f"Fixture coverage differs: {set(identifiers) ^ set(operations)}")
    for case in cases:
        method, path = operations[case["operationId"]]
        pattern = re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(path))
        if method != case["method"] or not re.fullmatch(pattern, case["path"].split("?", 1)[0]):
            raise ValueError(f"Fixture route mismatch: {case['operationId']}")
        if case["operationId"] == "exportLeagueData":
            if not case["path"].endswith("?format=json") or not isinstance(case.get("responseBody"), list):
                raise ValueError("Expected an explicit JSON export and array response")
        elif not isinstance(case.get("responseBody"), dict):
            raise ValueError(f"Missing response object: {case['operationId']}")
    print(f"Shared fixtures cover all {len(cases)} operations.")


if __name__ == "__main__":
    check()
