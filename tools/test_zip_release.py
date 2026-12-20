"""Regression cases for the ZIP release boundary. All identifiers here are test data."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import publish_release as pub
import zip_release as z


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def ledger(files):
    return "".join(f"{z.digest(value)}  {name}\n" for name, value in files.items()).encode()


def fixture(root):
    source = b"sample corresponding source material"
    images = {}
    for role in z.ROLES:
        manifest = "sha256:" + z.digest(role.encode())
        images[role] = {"reference": f"ghcr.io/p-r-t-r/bom-differ-{role}@{manifest}",
                        "manifestDigest": manifest, "imageId": "sha256:" + z.digest(manifest.encode())}
    manifest = {"schemaVersion": 2, "version": z.VERSION, "platform": "linux/amd64", "images": images,
                "correspondingSource": {"name": z.SOURCE, "sha256": z.digest(source)}}
    files = {name: b"fixture" for name in ("LICENSE", "THIRD-PARTY-NOTICES.md", "README.md",
                                           "sbom/backend.cdx.json", "sbom/gateway.cdx.json")}
    files["compose.yaml"] = b"services: {}"
    files["MANIFEST.json"] = encoded(manifest)
    files["SHA256SUMS"] = ledger(files)
    with zipfile.ZipFile(root / z.ZIP, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    public = {z.ZIP: (root / z.ZIP).read_bytes(), "MANIFEST.json": files["MANIFEST.json"], z.SOURCE: source}
    sums = ledger(public)
    q = {"schemaVersion": 1, "version": z.VERSION, "status": "QUALIFIED_FOR_OWNER_DISPATCH",
         "sourceRevision": "a" * 40, "archiveSha256": z.digest(public[z.ZIP]),
         "manifestSha256": z.digest(public["MANIFEST.json"]), "correspondingSourceSha256": z.digest(source),
         "images": {r: i["manifestDigest"] for r, i in images.items()},
         "imageArchiveSha256": {r: z.digest(r.encode()) for r in z.ROLES},
         "tagProtection": {"id":7, "updatedAt":"2026-12-13T10:00:00Z","bypassActors":[]},
         "securityDisposition": {"id": "CVE-2025-66382", "accessProfile": "trusted-lan-no-application-auth",
                                 "decision": "FIXED", "evidenceSha256": z.digest(b"test evidence")}}
    for field in ("materialDecisionSha256", "qualificationEvidenceSha256", "sealedAcceptanceEvidenceSha256"):
        q[field] = z.digest(field.encode())
    return {"MANIFEST.json": public["MANIFEST.json"], "SHA256SUMS": sums, "release-qualification.json": encoded(q)}


class ZipReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.records = fixture(self.root)

    def test_signed_materials(self):
        manifest, q, sums = z.catalog(self.records)
        p = z.predicate(self.records, "b" * 40)
        self.assertEqual(p["correspondingSource"]["sha256"], sums[z.SOURCE])
        self.assertEqual(p["images"]["backend"]["configDigest"], manifest["images"]["backend"]["imageId"])
        self.assertEqual(p["runtimeRevision"], q["sourceRevision"])
        z.check_zip(self.root / z.ZIP, self.records["MANIFEST.json"], self.root / "installed")
        self.assertTrue((self.root / "installed" / "compose.yaml").is_file())

    def test_previous_zip_is_accepted_only_as_the_rollback_baseline(self):
        baseline = "0.2.0"
        catalog = Path(__file__).resolve().parents[1] / "releases" / baseline
        records = {name: (catalog / name).read_bytes() for name in z.RECORDS}
        _, _, sums = z.catalog(records, baseline)
        old_zip, old_source = z.asset_names(baseline)
        signed = z.predicate(records, "76a94612e3c6aafd80d2e95b76a1de02d69940d8", baseline)
        self.assertEqual(signed["version"], baseline)
        self.assertEqual(signed["archiveSha256"], sums[old_zip])
        self.assertEqual(signed["correspondingSource"], {"name": old_source, "sha256": sums[old_source]})
        for wrong_records, version in ((records, z.VERSION), (self.records, baseline), (records, "0.4.0")):
            with self.subTest(version=version), self.assertRaises(ValueError):
                z.catalog(wrong_records, version)

    def test_wrong_profile_or_source(self):
        for changed in [{"securityDisposition": {"id": "CVE-2025-66382", "accessProfile": "authenticated-loopback"}},
                        {"correspondingSourceSha256": "0"*64}, {"status": "CANDIDATE"}]:
            q = json.loads(self.records["release-qualification.json"])
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                z.catalog({**self.records, "release-qualification.json": encoded({**q, **changed})})

    def test_sbom_subject_on_promotion(self):
        manifest, qualification, _ = z.catalog(self.records)
        transports = qualification["imageArchiveSha256"]
        path = self.root / "subjects.zip"
        for stale_role in (None, *z.ROLES):
            with zipfile.ZipFile(path, "w") as archive:
                for role, image in manifest["images"].items():
                    declared = "sha256:" + "0" * 64 if role == stale_role else image["manifestDigest"]
                    component = {"properties": [
                        {"name": "bom-differ:docker-config-id", "value": image["imageId"]},
                        {"name": "bom-differ:oci-manifest", "value": declared}],
                        "hashes": [{"alg": "SHA-256", "content": transports[role]}]}
                    archive.writestr(f"sbom/{role}.cdx.json", encoded({
                        "bomFormat": "CycloneDX", "components": [{"name": "fixture"}],
                        "metadata": {"component": component}}))
            if stale_role is None:
                z.check_sbom_subjects(path, manifest, transports)
            else:
                with self.assertRaisesRegex(ValueError, stale_role + " SBOM"):
                    z.check_sbom_subjects(path, manifest, transports)

    def test_private_receipt_fields_and_duplicates_fail_closed(self):
        for field in (None, "securityDisposition", "tagProtection"):
            q = json.loads(self.records["release-qualification.json"])
            target = q if field is None else q[field]
            target["internalNote"] = "private staging metadata"
            with self.subTest(field=field), self.assertRaises(ValueError):
                z.catalog({**self.records, "release-qualification.json": encoded(q)})
        with self.assertRaises(ValueError):
            z.public_json(b'{"version":"extra data", "version":"0.2.0"}')

    def test_unlisted_file_and_ambiguous_path(self):
        for index, name in enumerate(("extra.file", "../escaped", "ManIfESt.JsOn")):
            folder = self.root / str(index)
            folder.mkdir()
            records = fixture(folder)
            with zipfile.ZipFile(folder / z.ZIP, "a") as archive:
                archive.writestr(name, b"unexpected")
            with self.subTest(name=name), self.assertRaises(ValueError):
                z.check_zip(folder / z.ZIP, records["MANIFEST.json"], folder / "out")
            self.assertFalse((folder / "out").exists())

    def test_transport_must_be_unpublished_exact_pair(self):
        _, q, _ = z.catalog(self.records)
        assets = [{"name":r+".tar", "size":100, "id":i+1, "state":"uploaded",
                   "digest":"sha256:"+q["imageArchiveSha256"][r]} for i,r in enumerate(z.ROLES)]
        draft = {"tag_name":"oci-inputs-v"+z.VERSION, "target_commitish":"a"*40, "draft":True, "assets":assets}
        with patch.object(pub, "api_json", return_value=[[draft]]):
            self.assertEqual(set(pub.transport_assets("a"*40, q)), {"backend.tar","gateway.tar"})
        for change in ({"draft":False}, {"target_commitish":"b"*40}, {"assets":assets[:1]}):
            with patch.object(pub,"api_json",return_value=[[{**draft,**change}]]), self.assertRaises(ValueError):
                pub.transport_assets("a"*40, q)

    def test_lightweight_and_foreign_annotated_tags_rejected(self):
        ref = {"ref":"refs/tags/v"+z.VERSION, "object":{"type":"commit","sha":"a"*40}}
        with patch.object(pub,"api_json",return_value=[ref]), self.assertRaises(ValueError):
            pub.assert_tag("v"+z.VERSION, "a"*40)
        ref["object"]["type"] = "tag"
        with patch.object(pub,"api_json",side_effect=[[ref],{"tag":"v"+z.VERSION,"object":{"type":"commit","sha":"b"*40}}]), self.assertRaises(ValueError):
            pub.assert_tag("v"+z.VERSION, "a"*40)

    def test_anonymous_compose_defaults(self):
        manifest, _, _ = z.catalog(self.records)
        config = {"services": {r: {"image": manifest["images"][r]["reference"], "read_only":True,
                              "cap_drop":["ALL"], "networks":{"backend":None}} for r in z.ROLES},
                  "networks":{"backend":{"internal":True}}}
        config["services"]["gateway"]["ports"] = [{"target":8080, "published":"8080","host_ip":"0.0.0.0"}]
        (self.root / "compose.yaml").write_bytes(encoded(config))
        with patch.object(z.subprocess,"check_output",return_value=encoded(config)):
            self.assertEqual(z.check_compose(self.root,manifest), 8080)
        config["services"]["backend"]["pull_policy"] = "never"
        with patch.object(z.subprocess,"check_output",return_value=encoded(config)), self.assertRaises(ValueError):
            z.check_compose(self.root,manifest)

    def test_stable_draft_rejects_oci_transports(self):
        records = self.records
        _, _, sums = z.catalog(records)
        expected = {**sums, "SHA256SUMS":z.digest(records["SHA256SUMS"]),
                    "release-qualification.json":z.digest(records["release-qualification.json"])}
        for name in (z.ZIP,z.SOURCE):
            expected[name+".sha256"] = z.digest(f"{sums[name]}  {name}\n".encode())
        assets = [{"name":n,"id":i+1,"size":10,"state":"uploaded","digest":"sha256:"+expected[n]}
                  for i,n in enumerate(expected.keys()-pub.PROOF_NAMES)]
        draft = {"body":z.NOTES,"id":1,"draft":True,"prerelease":False,"name":"bom differ "+z.VERSION,
                 "tag_name":"v"+z.VERSION,"target_commitish":"a"*40,"assets":assets}
        with patch.object(pub,"api_json",return_value=[[draft]]):
            self.assertEqual(len(pub.metadata(z.VERSION,"a"*40,expected)[1]),5)
            draft["body"] = "unreviewed internal notes"
            with self.assertRaises(ValueError):
                pub.metadata(z.VERSION,"a"*40,expected)
            draft["body"] = z.NOTES
            draft["assets"].append({**assets[0], "name":"backend.tar"})
            with self.assertRaises(ValueError):
                pub.metadata(z.VERSION,"a"*40,expected)

    def test_exact_tag_protection(self):
        rule = {"id":7, "updated_at":"2026-12-13T16:31:12.765+03:00", "target":"tag", "enforcement":"active",
                "source_type":"Repository","source":"P-R-T-R/bom-differ","bypass_actors":[],
                "conditions":{"ref_name":{"include":["refs/tags/v"+z.VERSION],"exclude":[]}},
                "rules":[{"type":"update"},{"type":"deletion"}]}
        tag = "v" + z.VERSION
        pin = z.check_rule(rule, tag)
        public = {k:v for k,v in rule.items() if k != "bypass_actors"}
        public["updated_at"] = "2026-12-13T13:31:12.765Z"
        with patch.object(pub,"api_json",return_value=public):
            pub.assert_tag_protection(tag, pin)
        with self.assertRaises(ValueError):
            z.check_rule(public, tag)
        for change in ({"bypass_actors":[{"actor_id":1}]}, {"id":8}, {"enforcement":"disabled"},
                       {"target":"branch"}, {"source":"other/repository"}, {"rules":[{"type":"update"}]},
                       {"conditions":{"ref_name":{"include":["refs/tags/*"],"exclude":[]}}},
                       {"conditions":{"ref_name":{"include":["refs/tags/" + tag],"exclude":["refs/tags/" + tag]}}},
                       {"updated_at":"2026-12-13T13:31:12.766Z"}, {"updated_at":"2026-12-13T13:31:12Z"},
                       {"updated_at":"2026-12-13T13:31:12.76Z"}, {"updated_at":"2026-12-13T13:31:12.765"},
                       {"updated_at":"2026-12-13T13:31:12.765+01:00"}, {"updated_at":"2026-12-13T13:31:12.765-00:00"}):
            with self.subTest(change=change), patch.object(pub,"api_json",return_value={**public,**change}), self.assertRaises(ValueError):
                pub.assert_tag_protection(tag, pin)

        nano = {**pin, "updatedAt":"2026-12-13T16:31:12.765000001+03:00"}
        with self.assertRaises(ValueError):
            z.check_rule({**public,"updated_at":"2026-12-13T13:31:12.765000002Z"}, tag, nano)
        z.check_rule({**public,"updated_at":"2026-12-13T13:31:12.765000001Z"}, tag, nano)
        z.check_rule({**public,"updated_at":"2026-12-13T13:31:12.765000Z"}, tag, pin)
        midnight = {**pin, "updatedAt":"2026-12-14T01:00:00.000+03:00"}
        z.check_rule({**public,"updated_at":"2026-12-13T22:00:00Z"}, tag, midnight)
        with self.assertRaises(ValueError):
            z.check_rule(public, tag, {**pin, "bypassActors":[42]})


if __name__ == "__main__":
    unittest.main()
