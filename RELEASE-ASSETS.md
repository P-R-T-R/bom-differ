# Release assets

## v0.2.0 trusted-LAN ZIP

The release supplies the customer ZIP for Linux/amd64, its matching separate corresponding-source archive, two detached checksums, the release manifest, external SHA256SUMS, qualification record, Sigstore verification bundle and publisher trust-root snapshot. Both CycloneDX SBOMs and applicable third-party notices are in the ZIP. The two runtime images are pulled by pinned public GHCR digest. [Verification](RELEASE-VERIFICATION.md#v020-trusted-lan-zip)

## v0.1.0 offline release

Version `0.1.0` targets `linux/amd64`.

The manifest's source revision identifies the runtime application used to build the images.

Expected upload filenames after approval:

- `bom-differ-0.1.0-linux-amd64.tar.gz`
- `bom-differ-0.1.0-linux-amd64.tar.gz.sha256`
- `MANIFEST.json`

The sealed package is eligible for the separate publication decision. Consult the approved catalog for download availability.

The published release also supplies `SHA256SUMS`, `release-qualification.json`, `release.sigstore.jsonl` and `trusted-root.jsonl`. Obtain Sigstore trusted roots independently when verifying. [Release verification](RELEASE-VERIFICATION.md)
