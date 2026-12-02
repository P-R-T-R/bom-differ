# Release assets and integrity

The [manifest](MANIFEST.json) and [checksum list](SHA256SUMS) identify the frozen Linux/amd64 evaluation candidate `0.1.0-rc.1`. The archive is unavailable for customer download. The catalog contains reference configuration and copies of the archive's lifecycle scripts.

The manifest records the runtime source revision, image configuration IDs, OCI manifest digests, and SHA-256 values for the image archives and runtime SBOMs. The repository checksum list covers the manifest and the complete offline archive. The archive has its own internal checksum list for the extracted files.

## Verify an approved release

The release supplies three downloads: the offline archive, its detached `.sha256` file, and `MANIFEST.json`. The trusted `SHA256SUMS` list comes from the signed catalog commit referenced by the release tag. The frozen evaluation candidate has no public release tag.

1. Obtain the maintainer's signing fingerprint through an independently trusted channel and import the corresponding public key into GnuPG.
2. Clone the distribution repository and fetch the approved release tag. Set `tag` to that exact tag for the commands below. In the clone, run `git verify-commit "${tag}^{commit}"` and check the reported signing fingerprint against the trusted value. Stop on a signature error or fingerprint mismatch.
3. Save the three release downloads to a separate directory. From that directory, point `catalog` at the local clone and run the following. Substitute the exact downloaded archive filename for `$archive` and use the same verified tag.

```sh
git -C "$catalog" show "${tag}^{commit}:SHA256SUMS" > SHA256SUMS &&
  sha256sum --check --strict SHA256SUMS &&
  sha256sum --check --strict "$archive.sha256"
```

The first checksum check verifies both the archive and the manifest against the signed record. The second verifies the detached checksum supplied with the archive. Continue only when every check succeeds.

A changed archive requires a new digest and its own release record. Follow the [installation guide](INSTALL.md) inside the extracted release directory.
