#!/usr/bin/env python3
"""Recalculate the SHA-256 hash of each module zip in built/ and update the
matching JSON file in updates/ accordingly.

The JSON's "sha256" field is always refreshed. If the zip's version (parsed
from the "<module-id>-v<semver>.zip" filename) differs from the JSON's
"version", then "version", "versionCode" (+1) and "zipUrl" are updated too.

Usage:
    python3 update-hashes.py [--built-dir DIR] [--updates-dir DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

FILENAME_RE = re.compile(r"^(?P<id>.+?)-v(?P<ver>\d+(?:\.\d+){1,2})$")


def warn(msg: str) -> None:
    print(f"WARNING: {msg}", file=sys.stderr)


def die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def repo_json(obj) -> str:
    """Serialize to the repo's JSON style: 2-space indent, one space after
    each colon, CRLF line endings, UTF-8 with no BOM, no trailing newline."""
    text = json.dumps(obj, indent=2, ensure_ascii=False)
    return text.replace("\n", "\r\n")


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Refresh module zip hashes.")
    parser.add_argument("--built-dir", default=os.path.join(here, "built"))
    parser.add_argument("--updates-dir", default=os.path.join(here, "updates"))
    args = parser.parse_args()

    built_dir = args.built_dir
    updates_dir = args.updates_dir

    if not os.path.isdir(built_dir):
        die(f"Built directory not found: {built_dir}")
    if not os.path.isdir(updates_dir):
        die(f"Updates directory not found: {updates_dir}")

    zips = sorted(
        os.path.join(built_dir, name)
        for name in os.listdir(built_dir)
        if name.lower().endswith(".zip")
    )
    if not zips:
        warn(f"No .zip files found in {built_dir}")
        return 0

    updated = unchanged = skipped = 0

    for zip_path in zips:
        base = os.path.splitext(os.path.basename(zip_path))[0]
        m = FILENAME_RE.match(base)
        if not m:
            warn(f"Skipping {os.path.basename(zip_path)}: expected <module-id>-v<major.minor.patch>.zip")
            skipped += 1
            continue

        module_id = m["id"]
        version = "v" + m["ver"]

        with open(zip_path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()

        json_path = os.path.join(updates_dir, module_id + ".json")
        if not os.path.isfile(json_path):
            warn(f"Skipping {os.path.basename(zip_path)}: no updates/{module_id}.json")
            skipped += 1
            continue

        with open(json_path, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)

        changes = []

        if "sha256" in data and str(data["sha256"]) != digest:
            data["sha256"] = digest
            changes.append("sha256")

        if "version" in data and str(data["version"]) != version:
            old_version = str(data["version"])
            data["version"] = version
            changes.append(f"version ({old_version} -> {version})")

            if "versionCode" in data:
                data["versionCode"] = int(data["versionCode"]) + 1
                changes.append(f"versionCode -> {data['versionCode']}")

            if "zipUrl" in data:
                escaped_old = re.escape(old_version)
                # Version inside the release path segment, e.g. ...%2Fv1.0.0/...
                url = re.sub(escaped_old + r"(?=/)", version, data["zipUrl"])
                # Version inside the file name, e.g. ...gxr-xrcam-v1.0.0.zip
                url = re.sub(escaped_old + r"(?=\.\w+$)", version, url)
                data["zipUrl"] = url
                changes.append("zipUrl")

        if not changes:
            print(f"{module_id:<28} {digest}  (up to date)")
            unchanged += 1
            continue

        with open(json_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(repo_json(data))
        print(f"{module_id:<28} {digest}  ({', '.join(changes)})")
        updated += 1

    print()
    print(f"Done: {updated} updated, {unchanged} up to date, {skipped} skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
