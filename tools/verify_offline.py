"""Verify the customer archive and manifest using a GitHub Sigstore attestation."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPOSITORY = "P-R-T-R/bom-differ"
REPOSITORY_ID = "1480315618"
PREDICATE_TYPE = "https://github.com/P-R-T-R/bom-differ/release-authorization/v1"
SIGNER_WORKFLOW = REPOSITORY + "/.github/workflows/publish.yml"
ISSUER = "https://token.actions.githubusercontent.com"
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def expected_inputs(directory):
    manifest_path = directory / "MANIFEST.json"
    require(manifest_path.is_file() and not manifest_path.is_symlink(), "Missing or invalid MANIFEST.json")
    manifest = json.loads(manifest_path.read_bytes())
    version = manifest["version"]
    require(isinstance(version, str) and VERSION.fullmatch(version), "Invalid stable release version")
    archive = f"bom-differ-{version}-linux-amd64.tar.gz"
    sums = {}
    for line in (directory / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        checksum, separator, name = line.partition("  ")
        require(separator and SHA256.fullmatch(checksum) and name not in sums,
                "Invalid or duplicate checksum entry")
        sums[name] = checksum
    require(set(sums) == {archive, "MANIFEST.json"}, "Unexpected checksum inventory")
    for name, checksum in sums.items():
        path = directory / name
        require(path.is_file() and not path.is_symlink() and sha(path) == checksum,
                f"Checksum mismatch: {name}")
    require(manifest["platform"] == "linux/amd64"
            and manifest["distributionStatus"] == "EXTERNAL_DISTRIBUTION_APPROVED"
            and re.fullmatch(r"[0-9a-f]{40}", manifest["sourceRevision"])
            and set(manifest["images"]) == {"backend", "gateway"}, "Unexpected manifest")
    images = {}
    for role in ("backend", "gateway"):
        image = manifest["images"][role]
        for field in ("manifestDigest", "imageId"):
            require(re.fullmatch(r"sha256:[0-9a-f]{64}", image[field]),
                    f"Invalid {role} {field}")
        images[role] = {"name": f"ghcr.io/p-r-t-r/bom-differ-{role}",
                        "manifestDigest": image["manifestDigest"], "configDigest": image["imageId"]}
    return manifest, sums, images, archive


def verify(directory, trusted_root, workflow_commit):
    require(COMMIT.fullmatch(workflow_commit), "Supply the independently trusted full workflow commit")
    for name in ("SHA256SUMS", "release.sigstore.jsonl", "release-qualification.json"):
        path = directory / name
        require(path.is_file() and not path.is_symlink(), f"Missing or invalid {name}")
    require(trusted_root.is_file() and not trusted_root.is_symlink()
            and trusted_root.resolve() != (directory / "trusted-root.jsonl").resolve(),
            "Supply the trusted root obtained independently of the release")
    pred_type = PREDICATE_TYPE
    identity = json.loads((directory / "MANIFEST.json").read_bytes())
    if identity.get("schemaVersion") == 2:
        import zip_release as z

        records = {name: (directory / name).read_bytes() for name in z.RECORDS}
        _, _, sums = z.catalog(records, identity["version"])
        for name, value in sums.items():
            path = directory / name
            require(path.is_file() and not path.is_symlink() and sha(path) == value, f"Checksum mismatch: {name}")
        for name in z.asset_names(identity["version"]):
            require((directory / (name + ".sha256")).read_bytes() == f"{sums[name]}  {name}\n".encode(),
                    f"Detached checksum differs for {name}")
        expected = z.predicate(records, workflow_commit, identity["version"])
        pred_type = PREDICATE_TYPE.removesuffix("/v1") + "/v2"
    else:
        manifest, sums, images, archive = expected_inputs(directory)
        expected = {
            "schemaVersion": 1, "version": manifest["version"],
            "repository": REPOSITORY, "repositoryId": 1480315618,
            "publishCommit": workflow_commit, "runtimeRevision": manifest["sourceRevision"],
            "archiveSha256": sums[archive], "manifestSha256": sums["MANIFEST.json"],
            "qualificationSha256": sha(directory / "release-qualification.json"),
            "images": images, "approval": {"trigger": "workflow_dispatch", "actorId": 73823083},
        }
    command = [
        "gh", "attestation", "verify", str(directory / "SHA256SUMS"),
        "--repo", REPOSITORY,
        "--bundle", str(directory / "release.sigstore.jsonl"),
        "--custom-trusted-root", str(trusted_root),
        "--cert-oidc-issuer", ISSUER,
        "--signer-workflow", SIGNER_WORKFLOW,
        "--signer-digest", workflow_commit,
        "--source-digest", workflow_commit,
        "--source-ref", "refs/heads/main",
        "--deny-self-hosted-runners",
        "--predicate-type", pred_type,
        "--format", "json",
    ]
    result = subprocess.run(command, capture_output=True, check=True, timeout=120)
    verified = json.loads(result.stdout)
    require(isinstance(verified, list) and len(verified) == 1, "Expected exactly one verified attestation")
    evidence = verified[0]["verificationResult"]
    certificate = evidence["signature"]["certificate"]
    statement = evidence["statement"]
    require(certificate["sourceRepositoryIdentifier"] == REPOSITORY_ID,
            "Signing certificate has an unexpected repository ID")
    require(statement["predicateType"] == pred_type, "Unexpected predicate type")
    require(statement["predicate"] == expected, "The attested release decision does not match these files")
    print("Verified the release attestation, repository ID, workflow, archive, manifest, and image identities.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="Downloaded release files")
    parser.add_argument("--trusted-root", type=Path, required=True, help="Independently obtained Sigstore roots")
    parser.add_argument("--workflow-commit", required=True, help="Independently confirmed public main commit")
    args = parser.parse_args()
    try:
        verify(args.directory, args.trusted_root, args.workflow_commit)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(f"Release verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
