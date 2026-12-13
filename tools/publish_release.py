"""Publish the protected catalog's approved draft with job-scoped GitHub credentials."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error

import zip_release as z
from pathlib import Path

from check_distribution import digest, read_index, require
from verify_release import OCI_MANIFEST, REPOSITORY, registry_manifest

REPOSITORY_ID = 1480315618
OWNER_ID = 73823083
PACKAGE_PREFIX = "p-r-t-r/bom-differ-"
PREDICATE = f"https://github.com/{REPOSITORY}/release-authorization/v2"
OCI_CONFIG = "application/vnd.oci.image.config.v1+json"
OCI_INDEX = "application/vnd.oci.image.index.v1+json"
ROOT = Path(__file__).resolve().parents[1]
QUALIFICATION_FILE = "release-qualification.json"
PROOF_NAMES = {"SHA256SUMS", QUALIFICATION_FILE, "release.sigstore.jsonl", "trusted-root.jsonl"}
SHA256 = re.compile(r"[0-9a-f]{64}")
SHA1 = re.compile(r"[0-9a-f]{40}")


def command(*args, output=subprocess.PIPE, input_data=None):
    result = subprocess.run(args, input=input_data, stdout=output, stderr=subprocess.PIPE, timeout=600)
    if result.returncode:
        raise ValueError(f"{Path(args[0]).name} {args[1]} exited {result.returncode}")
    return result.stdout


def api(suffix="", *args, output=subprocess.PIPE):
    return command(
        "gh", "api", "--hostname", "github.com", f"repos/{REPOSITORY}{suffix}", *args, output=output
    )


def api_json(suffix="", *args):
    return json.loads(api(suffix, *args))


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_run():
    revision = os.environ.get("GITHUB_SHA", "")
    require(
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("GITHUB_SERVER_URL") == "https://github.com"
        and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
        and os.environ.get("GITHUB_REPOSITORY_ID") == str(REPOSITORY_ID)
        and os.environ.get("GITHUB_ACTOR_ID") == str(OWNER_ID)
        and os.environ.get("GITHUB_TRIGGERING_ACTOR") == "P-R-T-R"
        and os.environ.get("GITHUB_REF") == "refs/heads/main"
        and os.environ.get("GITHUB_REF_PROTECTED") == "true"
        and SHA1.fullmatch(revision),
        "Publication requires the owner's manual dispatch of protected public main",
    )
    require(
        command("git", "-C", str(ROOT), "rev-parse", "HEAD").decode().strip() == revision
        and not command("git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=normal"),
        "Checkout differs from the clean dispatch commit",
    )
    live = api_json()
    require(
        live["id"] == REPOSITORY_ID and live["full_name"] == REPOSITORY and live["visibility"] == "public"
        and live["default_branch"] == "main" and live["fork"] is False,
        "Unexpected publication repository",
    )
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    require(run_id.isascii() and run_id.isdecimal(), "Missing run identity")
    run = api_json(f"/actions/runs/{run_id}")
    require(
        run["event"] == "workflow_dispatch" and run["head_sha"] == revision and run["head_branch"] == "main"
        and run["head_repository"]["id"] == REPOSITORY_ID and run["path"] == ".github/workflows/publish.yml"
        and run["actor"]["id"] == run["triggering_actor"]["id"] == OWNER_ID,
        "Unexpected original or triggering workflow actor",
    )
    assert_current_main(revision)
    return revision


def assert_current_main(revision):
    branch = api_json("/branches/main")
    require(branch["protected"] is True and branch["commit"]["sha"] == revision,
            "Protected main changed. Restage and dispatch its reviewed release.")


def assert_tag_protection(tag, pin):
    rule = api_json(f"/rulesets/{pin['id']}")
    print(f"Ruleset {pin['id']} updated_at={rule.get('updated_at')!r}, reviewed={pin['updatedAt']!r}", flush=True)
    z.check_rule(rule, tag, reviewed=pin)


def assert_tag(tag, revision, *, create=False):
    refs = api_json(f"/git/matching-refs/tags/{tag}")
    exact = [ref for ref in refs if ref["ref"] == f"refs/tags/{tag}"]
    if not exact and not create:
        return False
    if not exact:
        assert_current_main(revision)
        obj = api_json("/git/tags", "--method", "POST", "-f", f"tag={tag}", "-f", f"message=bom differ {tag}",
                       "-f", f"object={revision}", "-f", "type=commit")
        require(obj["tag"] == tag and obj["object"]["sha"] == revision, "Annotated tag creation failed")
        created = api_json("/git/refs", "--method", "POST", "-f", f"ref=refs/tags/{tag}", "-f", f"sha={obj['sha']}")
        exact = [created]
    require(len(exact) == 1 and exact[0]["object"]["type"] == "tag", "Expected an annotated version tag")
    tagged = api_json("/git/tags/" + exact[0]["object"]["sha"])
    require(tagged["tag"] == tag and tagged["object"]["type"] == "commit" and tagged["object"]["sha"] == revision,
            "Annotated version tag differs from the accepted commit")
    return True


def load_catalog():
    files = read_index(ROOT)
    records = {name: files[z.PREFIX + name] for name in z.RECORDS}
    manifest, qualification, sums = z.catalog(records)
    expected = dict(sums)
    for name in (z.ZIP, z.SOURCE):
        expected[name + ".sha256"] = digest(f"{sums[name]}  {name}\n".encode())
    for name in ("SHA256SUMS", QUALIFICATION_FILE):
        expected[name] = digest(records[name])
    return records, manifest, qualification, expected


def metadata(version, revision, expected):
    pages = api_json("/releases?per_page=100", "--paginate", "--slurp")
    tag = f"v{version}"
    matches = [item for page in pages for item in page if item["tag_name"] == tag]
    require(len(matches) == 1, "Stage exactly one reviewed GitHub release draft for this version")
    release = matches[0]
    require(
        type(release["id"]) is int and release["id"] > 0 and release["name"] == f"bom differ {version}"
        and release["prerelease"] is False and release.get("body") == z.NOTES and release["target_commitish"] == revision and type(release["draft"]) is bool,
        "Release metadata differs from the reviewed version or commit",
    )
    assets = {}
    for asset in release["assets"]:
        name = asset["name"]
        require(name not in assets and name in (expected.keys() | PROOF_NAMES) and asset["state"] == "uploaded"
                and type(asset["id"]) is int and asset["id"] > 0 and type(asset["size"]) is int
                and 0 < asset["size"] <= (2 * 1024**3 if name.endswith(".tar.gz") else z.MAX_ZIP if name == z.ZIP else 2 * 1024**2)
                and re.fullmatch(r"sha256:[0-9a-f]{64}", asset["digest"] or ""),
                "Unexpected, incomplete or oversized release asset")
        if name in expected:
            require(asset["digest"] == "sha256:" + expected[name], f"Metadata digest differs for {name}")
        assets[name] = asset
    require((expected.keys() - PROOF_NAMES) <= assets.keys(), "The sealed ZIP, manifest, detached checksum and corresponding sources must exist")
    if not release["draft"]:
        require(PROOF_NAMES <= assets.keys() and assert_tag(tag, revision), "Public version lacks its evidence or tag")
    return release, assets


def download_assets(assets, work, names):
    for name in sorted(names):
        asset = assets[name]
        path = work / name
        with path.open("xb") as output:
            api(f"/releases/assets/{asset['id']}", "-H", "Accept: application/octet-stream", output=output)
        require(path.stat().st_size == asset["size"] and "sha256:" + file_hash(path) == asset["digest"],
                f"Downloaded bytes differ for {name}")


def transport_assets(revision, qualification):
    pages = api_json("/releases?per_page=100", "--paginate", "--slurp")
    matches = [r for page in pages for r in page if r["tag_name"] == "oci-inputs-v" + z.VERSION]
    require(len(matches) == 1 and matches[0]["draft"] is True and matches[0]["target_commitish"] == revision,
            "Missing unpublished OCI transport draft for the accepted commit")
    release = matches[0]
    assets = {a["name"]: a for a in release["assets"]}
    require(len(release["assets"]) == 2 and set(assets) == {r + ".tar" for r in z.ROLES}, "Unexpected transport inventory")
    for role in z.ROLES:
        a = assets[role + ".tar"]
        require(a["state"] == "uploaded" and type(a["id"]) is int and a["id"] > 0
                and 0 < a["size"] < 2 * 1024**3 and a["digest"] == "sha256:" + qualification["imageArchiveSha256"][role],
                "Incomplete or unqualified OCI transport")
    return assets


def copy_blob(archive, target, descriptor, media=None):
    value = descriptor["digest"]
    size = descriptor["size"]
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", value) and type(size) is int and size >= 0
            and (media is None or descriptor["mediaType"] == media), "Invalid OCI descriptor")
    path = "blobs/sha256/" + value.removeprefix("sha256:")
    member = archive.getmember(path)
    require(member.isfile() and member.size == size, "Incorrect OCI blob size/type")
    output = target / path
    if not output.exists():
        with archive.extractfile(member) as data, output.open("xb") as file:
            shutil.copyfileobj(data, file)
    require(file_hash(output) == value.removeprefix("sha256:"), "OCI blob digest mismatch")
    return output


def stage_image(source, target, approved, revision, version):
    require(file_hash(source) == approved["archiveSha256"], "Image archive digest mismatch")
    (target / "blobs" / "sha256").mkdir(parents=True)
    with tarfile.open(source, "r:") as archive:
        members = archive.getmembers()
        require(len(members) == len({member.name for member in members}), "Duplicate image archive member")
        index = json.load(archive.extractfile("index.json"))
        require(index["schemaVersion"] == 2 and index["mediaType"] == OCI_INDEX
                and len(index["manifests"]) == 1, "Expected a single-platform OCI archive")
        ref = index["manifests"][0]
        require(ref["digest"] == approved["manifestDigest"], "OCI manifest is not approved")
        manifest = json.loads(copy_blob(archive, target, ref, OCI_MANIFEST).read_bytes())
        require(manifest["schemaVersion"] == 2 and manifest["mediaType"] == OCI_MANIFEST
                and manifest["config"]["digest"] == approved["imageId"], "OCI configuration is not approved")
        config = json.loads(copy_blob(archive, target, manifest["config"], OCI_CONFIG).read_bytes())
        labels = config["config"]["Labels"]
        require(config["os"] == "linux" and config["architecture"] == "amd64"
                and labels["org.opencontainers.image.revision"] == revision
                and labels["org.opencontainers.image.version"] == version, "OCI platform or provenance differs")
        for layer in manifest["layers"]:
            copy_blob(archive, target, layer)
    (target / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}\n', encoding="utf-8")
    ref["annotations"] = {"org.opencontainers.image.ref.name": "approved"}
    (target / "index.json").write_text(json.dumps(index) + "\n", encoding="utf-8")


def image_address(role, version):
    return f"docker://ghcr.io/{PACKAGE_PREFIX}{role}:{version}"


def registry_state(auth, target):
    result = subprocess.run(["skopeo", "inspect", "--raw", "--authfile", str(auth), target],
                            capture_output=True, timeout=90)
    if result.returncode:
        # A denied or indeterminate lookup cannot establish that the version is unused.
        if re.search(rb"manifest unknown|name unknown", result.stderr.lower()):
            return None
        raise ValueError("Authenticated GHCR tag lookup failed")
    return "sha256:" + digest(result.stdout)


def assert_public_images(manifest):
    private = []
    for role, expected in manifest["images"].items():
        try:
            registry_manifest(PACKAGE_PREFIX + role, manifest["version"], expected)
        except urllib.error.HTTPError as error:
            if error.code not in {401, 403, 404}:
                raise
            private.append(PACKAGE_PREFIX + role)
    require(not private, "GHCR anonymous access is pending for " + ", ".join(private)
            + ". Complete package visibility setup and rerun publication.")


def seed(work, manifest, revision, version, publish, pin):
    if publish:
        assert_public_images(manifest)
        return
    auth = work / "registry-auth.json"
    command("skopeo", "login", "--authfile", str(auth), "--username", "P-R-T-R", "--password-stdin",
            "ghcr.io", input_data=(os.environ["GH_TOKEN"] + "\n").encode())
    try:
        wanted = {role: image["manifestDigest"] for role, image in manifest["images"].items()}
        states = {role: registry_state(auth, image_address(role, version)) for role in wanted}
        require(all(states[role] in {None, wanted[role]} for role in wanted), "GHCR version collision")
        for role, expected in wanted.items():
            target = image_address(role, version)
            assert_current_main(revision)
            state = registry_state(auth, target)
            require(state in {None, expected}, f"GHCR version collision for {role}")
            if state is None:
                assert_tag_protection("v" + version, pin)
                command("skopeo", "copy", "--preserve-digests", "--dest-authfile", str(auth),
                        f"oci:{work / role}:approved", target)
            require(registry_state(auth, target) == expected, f"Remote OCI digest differs for {role}")
            print(f"Verified ghcr.io/{PACKAGE_PREFIX}{role}:{version} {expected}", flush=True)
    finally:
        auth.unlink(missing_ok=True)
    assert_public_images(manifest)


def verify_bundle(work, revision, expected_predicate, trusted_root):
    verified = command(
        "gh", "attestation", "verify", str(work / "SHA256SUMS"), "--bundle", str(work / "release.sigstore.jsonl"),
        "--custom-trusted-root", str(trusted_root), "--repo", REPOSITORY,
        "--signer-workflow", f"{REPOSITORY}/.github/workflows/publish.yml", "--source-ref", "refs/heads/main",
        "--source-digest", revision, "--signer-digest", revision, "--predicate-type", PREDICATE,
        "--deny-self-hosted-runners", "--format", "json",
    )
    results = json.loads(verified)
    require(len(results) == 1, "Expected exactly one verified release attestation")
    evidence = results[0]["verificationResult"]
    statement = evidence["statement"]
    require(evidence["signature"]["certificate"]["sourceRepositoryIdentifier"] == str(REPOSITORY_ID)
            and statement["predicateType"] == PREDICATE and statement["predicate"] == expected_predicate,
            "Attestation repository identity or predicate differs from the reviewed release")


def trusted_root(work):
    root = work / "verified-trusted-root.jsonl"
    with root.open("xb") as output:
        command("gh", "attestation", "trusted-root", output=output)
    require(0 < root.stat().st_size <= 2 * 1024**2, "Unexpected Sigstore trust root length")
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("seed", "prepare", "publish"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--bundle", type=Path)
    args = parser.parse_args()
    revision = validate_run()
    files, manifest, qualification, expected = load_catalog()
    version = manifest["version"]
    tag = f"v{version}"
    assert_tag_protection(tag, qualification["tagProtection"])
    release, assets = metadata(version, revision, expected)
    assert_tag(tag, revision)
    work = args.work
    attestation = z.predicate(files, revision)
    if args.phase == "seed":
        work.mkdir(mode=0o700)
        if release["draft"]:
            download_assets(assets, work, set(assets) - PROOF_NAMES)
            z.check_zip(work / z.ZIP, files["MANIFEST.json"], work / "customer")
            z.check_sbom_subjects(work / z.ZIP, manifest, qualification["imageArchiveSha256"])
            z.check_compose(work / "customer", manifest)
            transports = transport_assets(revision, qualification)
            download_assets(transports, work, transports)
            for role, image in manifest["images"].items():
                approved = {**image, "archiveSha256": qualification["imageArchiveSha256"][role]}
                stage_image(work / (role + ".tar"), work / role, approved, qualification["sourceRevision"], version)
        seed(work, manifest, revision, version, not release["draft"], qualification["tagProtection"])
        return
    if args.phase == "prepare":
        work.mkdir(mode=0o700)
        download_assets(assets, work, set(assets))
        z.check_zip(work / z.ZIP, files["MANIFEST.json"])
        z.check_sbom_subjects(work / z.ZIP, manifest, qualification["imageArchiveSha256"])
        for name in ("SHA256SUMS", QUALIFICATION_FILE):
            if not (work / name).exists():
                (work / name).write_bytes(files[name])
        (work / "predicate.json").write_text(json.dumps(attestation), encoding="utf-8")
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
            print("attest=" + ("false" if "release.sigstore.jsonl" in assets else "true"), file=output)
            print(f"version={version}", file=output)
        return

    require(file_hash(work / "SHA256SUMS") == expected["SHA256SUMS"], "Local checksum index changed")
    require(file_hash(work / QUALIFICATION_FILE) == expected[QUALIFICATION_FILE], "Local qualification record changed")
    root = trusted_root(work)
    if "trusted-root.jsonl" not in assets:
        shutil.copyfile(root, work / "trusted-root.jsonl")
    elif (work / "trusted-root.jsonl").read_bytes() != root.read_bytes():
        # Sigstore TUF metadata can evolve. Existing copies must still validate the same signed evidence.
        print("Verifying the previously staged publication-time Sigstore root.", flush=True)
    if "release.sigstore.jsonl" not in assets:
        require(args.bundle and args.bundle.is_file(), "The new attestation bundle is missing")
        shutil.copyfile(args.bundle, work / "release.sigstore.jsonl")
    verify_bundle(work, revision, attestation, root)
    if (work / "trusted-root.jsonl").read_bytes() != root.read_bytes():
        verify_bundle(work, revision, attestation, work / "trusted-root.jsonl")
    assert_public_images(manifest)
    proof_hashes = {name: file_hash(work / name) for name in PROOF_NAMES}
    expected.update(proof_hashes)
    assert_current_main(revision)
    release, assets = metadata(version, revision, expected)
    if release["draft"]:
        assert_tag_protection(tag, qualification["tagProtection"])
        assert_tag(tag, revision, create=True)
        for name in sorted(PROOF_NAMES - assets.keys()):
            assert_current_main(revision)
            command("gh", "release", "upload", tag, "--repo", REPOSITORY, str(work / name))
        release, assets = metadata(version, revision, expected)
        require(PROOF_NAMES <= assets.keys(), "Release proof upload incomplete")
        with tempfile.TemporaryDirectory() as temp:
            download_assets(assets, Path(temp), set(assets))
        assert_current_main(revision)
        require(assert_tag(tag, revision), "The release tag is missing")
        assert_public_images(manifest)
        assert_tag_protection(tag, qualification["tagProtection"])
        notes = work / "public-notes.md"
        notes.write_bytes(z.NOTES.encode())
        command("gh", "release", "edit", tag, "--repo", REPOSITORY, "--verify-tag", "--draft=false", "--notes-file", str(notes))
        public, _ = metadata(version, revision, expected)
        require(public["id"] == release["id"] and not public["draft"], "The exact draft did not become public")
    print(f"https://github.com/{REPOSITORY}/releases/tag/{tag}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        # subprocess stderr can contain authenticated URLs, so commands report only exit codes.
        print(f"Publication stopped. {error}", file=sys.stderr)
        sys.exit(1)
