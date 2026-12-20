"""Check the exact Git index prepared for distribution."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

import zip_release
from pathlib import Path

CATALOG = {
    "CHANGELOG.md", "COMPATIBILITY.md", "INSTALL.md", "LICENSE", "MANIFEST.json",
    "NOTICE", "README.md", "RELEASE-ASSETS.md", "SECURITY.md", "SHA256SUMS",
    "THIRD_PARTY_NOTICES.md", "TROUBLESHOOTING.md", "compose.yaml",
    "customer-settings.env.example", "nginx.conf",
}
SCRIPTS = {
    "init-auth.sh", "install.sh", "lib.sh", "smoke.sh", "uninstall.sh", "verify.sh",
}
REPOSITORY_FILES = {
    ".gitattributes", ".gitignore",
    ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/CODEOWNERS",
    ".github/workflows/distribution.yml", ".github/workflows/verify-release.yml",
    ".github/workflows/publish.yml", "tools/publish_release.py", "tools/verify_offline.py",
    "release-qualification.json", "RELEASE-VERIFICATION.md", "tools/zip_release.py",
    "tools/accept_browser_v030.mjs", "tools/accept_zip_v030.sh",
    "tools/accept_browser.mjs", "tools/accept_zip.sh", "tools/test_zip_release.py",
    "tools/check_distribution.py", "tools/verify_release.py", "tools/license-files.sha256",
}
ALLOWED = CATALOG | REPOSITORY_FILES | SCRIPTS
LICENSE_INVENTORY = "tools/license-files.sha256"
FROZEN_VERSION = "0.1.0-rc.1"
# Keep existing version pins when adding a newly reviewed release inventory.
LICENSE_INVENTORY_PINS = {
    FROZEN_VERSION: "3c68fb13798f466edec07244f30407e64e72b014374dc730b5a4760ce3c81663",
    "0.1.0": "bd3bd7972c1d772c009ef9a39c9283d6a316d40cc2aaac77acbb576ad982304e",
}
FROZEN_ARCHIVE = "65d5f190aa5aa5bdf7647fd35731a2b7af9970c7b6af253169ee064cf632d3ea"
FROZEN_MANIFEST = "4c8c106706137bbf27cfe87cb300440684c498c630af1437655b34764ad45a0f"
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-rc\.[1-9][0-9]*)?"
SHA256 = r"[0-9a-f]{64}"
PRIVATE_MARKERS = re.compile(
    r"(?:^|[\s'\"(])(?:[a-z]:[/\\](?:[^/\\\s]+[/\\])+|/(?:home|Users)/[^/\s]+/)|"
    r"github\.com/(?!P-R-T-R/)[a-z0-9_-]+/bom-differ(?:\.git)?\b|"
    r"https?://(?:[a-z0-9-]+\.)+(?:internal|local)\b|"
    r"[-]{5}BEGIN [A-Z ]*PRIVATE KEY[-]{5}|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16})\b",
    re.IGNORECASE | re.MULTILINE,
)
INTERNAL = "INTERNAL_EVALUATION_ONLY"
APPROVED = "EXTERNAL_DISTRIBUTION_APPROVED"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def records(output):
    for entry in output.split(b"\0"):
        if entry:
            metadata, path = entry.decode("utf-8").split("\t", 1)
            yield metadata.split(), path


def verify_path(path, mode, allowed):
    require(path in allowed, f"Unapproved publication path: {path!r}")
    expected = "100755" if path in SCRIPTS else "100644"
    require(mode == expected, f"Expected Git mode {expected} for {path!r}")


def read_blob(root, oid, path):
    data = git(root, "cat-file", "blob", oid)
    require(data and b"\0" not in data, f"Empty or binary file: {path}")
    content = data.decode("utf-8")
    # Two reviewed upstream texts contain a sed expression and a standard
    # Windows documentation path. Exempt only the exact match in exact bytes.
    upstream_examples = {
        ("licenses/license-texts/alpine/bzip2-1.0.8-r6/APKBUILD",
         "7e046e9c4b1c265af9791a790049ed864c361c0949b9cd68564a48bc0f672de2"):
            "'s:\\$(PREFIX)/man:\\$(PREFIX)/share/",
        ("licenses/license-texts/alpine/krb5-1.22.3-r0/krb5-1.22.3.tar.gz/README",
         "3f4031fe195ba1c50fb14f74f43ae5cc79c2b916115a92268e587a0532e1e2e5"):
            " C:\\ProgramData\\MIT\\",
    }
    benign = upstream_examples.get((path, hashlib.sha256(data).hexdigest()))
    for match in PRIVATE_MARKERS.finditer(content):
        require(match.group() == benign, f"Private material or secret signature in {path}")
    return data


def vendor_inventory(root, entries):
    require("MANIFEST.json" in entries, "Release manifest is required for inventory review")
    manifest_mode, manifest_oid = entries["MANIFEST.json"]
    verify_path("MANIFEST.json", manifest_mode, ALLOWED)
    version = json.loads(read_blob(root, manifest_oid, "MANIFEST.json"))["version"]
    require(isinstance(version, str) and version in LICENSE_INVENTORY_PINS,
            "Release manifest has no reviewed third-party inventory pin")

    require(LICENSE_INVENTORY in entries, "Third-party material inventory is required")
    mode, oid = entries[LICENSE_INVENTORY]
    verify_path(LICENSE_INVENTORY, mode, ALLOWED)
    contents = read_blob(root, oid, LICENSE_INVENTORY)
    require(digest(contents) == LICENSE_INVENTORY_PINS[version],
            f"Third-party inventory differs from the reviewed snapshot for {version}")
    return parse_sums(contents)


def read_files(root, entries, cache):
    inventory = vendor_inventory(root, entries)
    allowed = ALLOWED | inventory.keys() | {
        f"releases/{version}/{name}" for version in zip_release.ZIP_VERSIONS for name in zip_release.RECORDS
    }
    require(inventory.keys() <= entries.keys(), "Third-party material inventory is incomplete")
    files = {}
    for path, (mode, oid) in entries.items():
        verify_path(path, mode, allowed)
        if oid not in cache:
            cache[oid] = read_blob(root, oid, path)
        files[path] = cache[oid]
        if path in inventory:
            require(digest(files[path]) == inventory[path], f"Third-party checksum mismatch for {path}")
    for version in zip_release.ZIP_VERSIONS:
        prefix = f"releases/{version}/"
        records = {k.removeprefix(prefix): v for k, v in files.items() if k.startswith(prefix)}
        if records:
            require(records.keys() == zip_release.RECORDS, "ZIP qualification catalog is incomplete")
            zip_release.catalog(records, version)
    return files


def read_index(root):
    entries = {}
    for (mode, oid, stage), path in records(git(root, "ls-files", "--stage", "-z")):
        require(stage == "0", f"Unresolved Git index entry: {path!r}")
        entries[path] = (mode, oid)
    return read_files(root, entries, {})


def verify_history(root):
    head = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "HEAD"],
        capture_output=True, check=False,
    )
    if head.returncode == 1:
        return
    head.check_returncode()
    require(git(root, "rev-parse", "--is-shallow-repository").strip() == b"false",
            "Complete Git history is required")
    commits = git(root, "log", "HEAD", "--format=%T %P").decode().splitlines()
    cache = {}
    checked_trees = set()
    for commit in commits:
        tree, *parents = commit.split()
        if tree in checked_trees:
            continue
        entries = {}
        for (mode, kind, oid), path in records(git(root, "ls-tree", "-r", "-z", tree)):
            require(kind == "blob", f"Unexpected Git object type for {path!r}")
            entries[path] = (mode, oid)
        if not parents and not entries and not git(root, "ls-tree", "-z", tree):
            continue
        read_files(root, entries, cache)
        checked_trees.add(tree)


def parse_sums(data):
    sums = {}
    for line in data.decode().splitlines():
        checksum, separator, name = line.partition("  ")
        require(separator and re.fullmatch(SHA256, checksum) and name and name not in sums,
                "Invalid or duplicate SHA256SUMS entry")
        sums[name] = checksum
    return sums


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_catalog(files):
    missing = ALLOWED - files.keys()
    require(not missing, f"Required distribution files missing: {', '.join(sorted(missing))}")
    title = files["LICENSE"].decode().splitlines()[0]
    require("draft" not in title.casefold(), "A draft license belongs outside the publication index")

    manifest = json.loads(files["MANIFEST.json"])
    version = manifest["version"]
    require(manifest["schemaVersion"] == 1 and re.fullmatch(VERSION, version)
            and manifest["platform"] == "linux/amd64", "Invalid manifest version, schema, or platform")
    require(manifest["distributionStatus"] in {INTERNAL, APPROVED}, "Invalid manifest distribution status")
    require(re.fullmatch(r"[0-9a-f]{40}", manifest["sourceRevision"]), "Invalid manifest source revision")
    require(set(manifest["images"]) == {"backend", "gateway"}, "Unexpected manifest image inventory")
    for role, image in manifest["images"].items():
        require(re.fullmatch(rf"sha256:{SHA256}", image["imageId"])
                and re.fullmatch(rf"sha256:{SHA256}", image["manifestDigest"]),
                f"Invalid {role} image identity")
        require(image["reference"] == f"bom-differ/customer-{role}:{version}"
                and image["archive"] == f"images/{role}.tar"
                and image["sbom"] == f"sbom/{role}.cdx.json"
                and re.fullmatch(SHA256, image["archiveSha256"])
                and re.fullmatch(SHA256, image["sbomSha256"]), f"Invalid {role} archive or SBOM metadata")
        require(digest(files[f"licenses/sbom/{role}.cdx.json"]) == image["sbomSha256"],
                f"Versioned SBOM checksum mismatch for {role}")

    archive = f"bom-differ-{version}-linux-amd64.tar.gz"
    sums = parse_sums(files["SHA256SUMS"])
    require(set(sums) == {archive, "MANIFEST.json"}, "SHA256SUMS must identify the archive and manifest")
    require(sums["MANIFEST.json"] == digest(files["MANIFEST.json"]), "Staged manifest checksum mismatch")
    if version == FROZEN_VERSION:
        require(sums[archive] == FROZEN_ARCHIVE and sums["MANIFEST.json"] == FROZEN_MANIFEST
                and manifest["distributionStatus"] == INTERNAL,
                "The frozen candidate must retain its accepted identity and internal evaluation status")
    else:
        require(sums[archive] != FROZEN_ARCHIVE, "The frozen candidate cannot be assigned a different version")
    return manifest, sums


def render_compose(root, env):
    return json.loads(subprocess.check_output(
        ["docker", "compose", "--env-file", "customer-settings.env.example",
         "-f", "compose.yaml", "config", "--format", "json"], cwd=root, env=env,
        stderr=subprocess.PIPE,
    ))


def bind_creation_proof(root, env, config):
    # Older Compose JSON omits false. Probe the same input with the explicit
    # flags inverted to prove each omitted value came from a literal false.
    if not any(
        "create_host_path" not in (mount.get("bind") or {})
        for service in config["services"].values() for mount in service.get("volumes", [])
        if mount.get("type") == "bind"
    ):
        return set()
    path = root / "compose.yaml"
    inverted, count = re.subn(
        rb"(?m)^([ \t]+create_host_path:[ \t]+)false(?=[ \t]*(?:#[^\r\n]*)?\r?$)",
        rb"\g<1>true", path.read_bytes(),
    )
    if not count:
        return set()
    path.write_bytes(inverted)
    proof = render_compose(root, env)
    return {
        (role, mount["target"])
        for role, service in proof["services"].items() for mount in service.get("volumes", [])
        if mount.get("type") == "bind" and (mount.get("bind") or {}).get("create_host_path") is True
    }


def check_bind_mounts(role, volumes, expected_sources, creation_proof):
    require(len(volumes) == len(expected_sources), f"Compose {role} has an unexpected number of mounts")
    seen = set()
    for mount in volumes:
        target = mount.get("target")
        require(target in expected_sources, f"Compose {role} has an unexpected mount target")
        label = f"Compose {role} mount {target}"
        require(target not in seen, f"{label} is duplicated")
        seen.add(target)
        require(mount.get("type") == "bind", f"{label} must use a bind mount")
        require(mount.get("read_only") is True, f"{label} must be read only")
        source = mount.get("source")
        require(isinstance(source, str) and Path(source).is_absolute()
                and Path(source).resolve() == expected_sources[target],
                f"{label} must use its expected absolute source")
        bind = mount.get("bind", {})
        require(set(mount) <= {"type", "source", "target", "read_only", "bind"}
                and isinstance(bind, dict) and set(bind) <= {"create_host_path"},
                f"{label} has unexpected mount options")
        if "create_host_path" in bind:
            require(bind["create_host_path"] is False, f"{label} must disable host path creation")
        else:
            require((role, target) in creation_proof,
                    f"{label} must explicitly set create_host_path to false")


def check_compose(files):
    settings = {}
    for raw in files["customer-settings.env.example"].decode().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        require(separator and key not in settings and value, "Invalid customer settings assignment")
        settings[key] = value
    require(set(settings) == {
        "BOM_DIFF_CUSTOMER_PROJECT", "BOM_DIFF_CUSTOMER_PORT",
        "BOM_DIFF_CUSTOMER_BACKEND_MEMORY_MB", "BOM_DIFF_CUSTOMER_GATEWAY_MEMORY_MB",
        "BOM_DIFF_CUSTOMER_BACKEND_CPUS", "BOM_DIFF_CUSTOMER_GATEWAY_CPUS",
    }, "Unexpected fields in customer settings example")
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", settings["BOM_DIFF_CUSTOMER_PROJECT"]),
            "Invalid Compose project name in customer settings")

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        for name in ("compose.yaml", "customer-settings.env.example", "nginx.conf"):
            (root / name).write_bytes(files[name])
        env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("COMPOSE_", "BOM_DIFF_CUSTOMER_"))
        }
        env.update({
            "BACKEND_IMAGE_ID": "sha256:" + "1" * 64,
            "GATEWAY_IMAGE_ID": "sha256:" + "2" * 64,
            "BOM_DIFF_CUSTOMER_STATE_DIR": str(root / "state"),
        })
        config = render_compose(root, env)
        creation_proof = bind_creation_proof(root, env, config)
    services = config["services"]
    require(set(services) == {"backend", "gateway"}, "Unexpected Compose services")
    require(set(config["networks"]) == {"backend", "ingress"}
            and config["networks"]["backend"].get("internal") is True,
            "Compose backend must use a private network")
    require(set(services["backend"]["networks"]) == {"backend"}
            and set(services["gateway"]["networks"]) == {"backend", "ingress"},
            "Unexpected Compose network attachment")

    mounts = {
        "backend": {"/run/bom-differ": root / "state/credentials/backend"},
        "gateway": {
            "/etc/nginx/bom-differ.conf.template": root / "nginx.conf",
            "/run/bom-differ/htpasswd": root / "state/credentials/htpasswd",
        },
    }
    for role, service in services.items():
        require(service["image"] == env[f"{role.upper()}_IMAGE_ID"] and service["pull_policy"] == "never"
                and service["platform"] == "linux/amd64" and "build" not in service,
                f"Compose {role} must use its local immutable image")
        require(service.get("read_only") is True and service.get("cap_drop") == ["ALL"]
                and "no-new-privileges:true" in service.get("security_opt", [])
                and not service.get("privileged") and not service.get("cap_add")
                and not service.get("network_mode") and not service.get("devices")
                and not service.get("volumes_from"), f"Unexpected runtime privilege for {role}")
        check_bind_mounts(role, service.get("volumes", []), mounts[role], creation_proof)

    require(not services["backend"].get("ports"), "Compose backend must not publish ports")
    ports = services["gateway"]["ports"]
    require(len(ports) == 1 and ports[0].get("host_ip") == "127.0.0.1"
            and str(ports[0].get("published")) == "18021" and ports[0].get("target") == 8080
            and ports[0].get("protocol") == "tcp",
            "Compose gateway must publish its default port on IPv4 loopback only")
    nginx = files["nginx.conf"].decode()
    require(re.search(r'^\s*auth_basic "[^"]+";', nginx, re.MULTILINE)
            and re.search(r"^\s*auth_basic_user_file /run/bom-differ/htpasswd;", nginx, re.MULTILINE)
            and len(re.findall(r"^\s*auth_basic\s+off\s*;", nginx, re.MULTILINE)) == 1
            and re.search(r"location\s+=\s+/health\s*\{\s*auth_basic\s+off\s*;", nginx),
            "Nginx must require Basic authentication outside the health route")


def check_scripts(files, shell):
    for name in sorted(SCRIPTS):
        data = files[name]
        require(data.startswith(b"#!/bin/sh\n") and b"\r" not in data,
                f"Expected a POSIX shell script with LF endings: {name}")
        result = subprocess.run([shell, "-n"], input=data, capture_output=True, check=False)
        require(result.returncode == 0, f"POSIX shell syntax check failed for {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--compose", action="store_true", help="Render Compose locally without starting containers")
    parser.add_argument("--history", action="store_true", help="Check all commits reachable from HEAD")
    parser.add_argument("--shell", default="sh", help="POSIX shell used to check scripts")
    args = parser.parse_args()
    try:
        files = read_index(args.root)
        validate_catalog(files)
        check_scripts(files, args.shell)
        if args.compose:
            check_compose(files)
        if args.history:
            verify_history(args.root)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(f"Distribution check failed: {error}", file=sys.stderr)
        return 1
    print(f"Checked {len(files)} staged files against the public distribution policy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
