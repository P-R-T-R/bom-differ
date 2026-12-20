"""Verify the approved release assets and OCI manifests as an anonymous customer."""

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request

import zip_release as z
from pathlib import Path

from check_distribution import (
    APPROVED, FROZEN_ARCHIVE, FROZEN_VERSION, digest, read_index, require, validate_catalog,
)

REPOSITORY = "P-R-T-R/bom-differ"
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"


def request(url, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60)


def published_release(manifest, sums, tag, output=None, records=None):
    if records:
        archive, source = z.asset_names(manifest["version"])
        expected = {**sums, "SHA256SUMS": digest(records["SHA256SUMS"]),
                    source + ".sha256": digest(f"{sums[source]}  {source}\n".encode())}
    else:
        archive = f"bom-differ-{manifest['version']}-linux-amd64.tar.gz"
        require(manifest["distributionStatus"] == APPROVED and manifest["version"] != FROZEN_VERSION
                and sums[archive] != FROZEN_ARCHIVE, "Catalog is ineligible for public distribution")
        expected = {**sums, "SHA256SUMS": digest(
            (f"{sums[archive]}  {archive}\n{sums['MANIFEST.json']}  MANIFEST.json\n").encode())}
    expected[archive + ".sha256"] = digest(f"{sums[archive]}  {archive}\n".encode())
    verification_files = {"release.sigstore.jsonl", "trusted-root.jsonl", "release-qualification.json"}
    api = f"https://api.github.com/repos/{REPOSITORY}"
    with request(f"{api}/releases/tags/{tag}", {"Accept": "application/vnd.github+json"}) as reply:
        release = json.load(reply)
    require(release["tag_name"] == tag and release["draft"] is False
            and release["prerelease"] is ("-rc." in tag), "Unexpected published release metadata")
    assets = release["assets"]
    require(len(assets) == len(expected) + len(verification_files)
            and {a["name"] for a in assets} == set(expected) | verification_files,
            "Unexpected published release assets")
    for asset in assets:
        name = asset["name"]
        if name in verification_files:
            require(asset["size"] <= 4 * 1024**2
                    and re.fullmatch(r"sha256:[0-9a-f]{64}", asset["digest"]),
                    f"Unexpected verification material: {name}")
            expected[name] = (digest(records[name]) if records and name in records
                              else asset["digest"].removeprefix("sha256:"))
        url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{name}"
        require(asset["state"] == "uploaded" and asset["browser_download_url"] == url
                and asset["digest"] == "sha256:" + expected[name], f"Unexpected metadata for {name}")
        with request(url) as reply:
            if output is None:
                downloaded = hashlib.file_digest(reply, "sha256").hexdigest()
            else:
                h = hashlib.sha256()
                with (output / name).open("xb") as target:
                    while chunk := reply.read(1024 * 1024):
                        h.update(chunk)
                        target.write(chunk)
                downloaded = h.hexdigest()
        require(downloaded == expected[name], f"Anonymous download checksum mismatch for {name}")


def registry_manifest(package, version, expected):
    scope = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{package}:pull"})
    with request(f"https://ghcr.io/token?{scope}") as reply:
        token = json.load(reply)["token"]
    url = f"https://ghcr.io/v2/{package}/manifests/{version}"
    with request(url, {"Accept": OCI_MANIFEST, "Authorization": f"Bearer {token}"}) as reply:
        require(reply.headers.get_content_type() == OCI_MANIFEST, "Registry manifest has the wrong media type")
        max_size = 4 * 1024**2
        data = reply.read(max_size + 1)
    require(len(data) <= max_size and "sha256:" + digest(data) == expected["manifestDigest"],
            "Anonymous registry manifest digest mismatch")
    require(json.loads(data)["config"]["digest"] == expected["imageId"],
            "Anonymous registry manifest config identity mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--backend-package", required=True)
    parser.add_argument("--gateway-package", required=True)
    parser.add_argument("--output", type=Path, help="New directory for the verified public downloads")
    args = parser.parse_args()
    packages = {"backend": args.backend_package, "gateway": args.gateway_package}
    try:
        require(len(set(packages.values())) == 2 and
                all(re.fullmatch(r"p-r-t-r/[a-z0-9][a-z0-9._-]{0,127}", package)
                    for package in packages.values()), "Expected distinct packages in the public GHCR namespace")
        files = read_index(Path(__file__).resolve().parents[1])
        records = None
        if args.version in z.ZIP_VERSIONS:
            records = {name: files[f"releases/{args.version}/{name}"] for name in z.RECORDS}
            manifest, _, sums = z.catalog(records, args.version)
            require(packages == {r: f"p-r-t-r/bom-differ-{r}" for r in z.ROLES}, "Invalid public package names")
        else:
            manifest, sums = validate_catalog(files)
        require(args.version == manifest["version"], "Dispatch version must match the reviewed catalog exactly")
        if args.output:
            args.output.mkdir(mode=0o700)
        published_release(manifest, sums, f"v{args.version}", args.output, records)
        for role, package in packages.items():
            registry_manifest(package, args.version, manifest["images"][role])
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"Public release verification failed: {error}", file=sys.stderr)
        return 1
    print("Verified the anonymous release asset downloads and both OCI manifest identities.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
