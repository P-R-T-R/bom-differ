# bom differ 0.1.0

Compare two bills of materials by item name and copy the result into a spreadsheet. Each workbook can be XLSX, XLS, CSV or TSV and up to 10 MiB. The result shows added and removed items, old and new quantities, and the difference.

The Linux/amd64 offline archive supplies both images, Compose, configuration, lifecycle scripts, an adopted product license and corresponding third-party sources. The backend contains readable Python modules, and the gateway serves compiled browser JavaScript. The service runs locally with authentication and binds to an IPv4 loopback address.

Start with the [installation and rollback instructions](INSTALL.md). Verify the signed catalog and both checksums before using the archive. Obtain the publisher's full primary and signing fingerprints through an independently authenticated channel. [Release downloads](https://github.com/P-R-T-R/bom-differ/releases/tag/v0.1.0) · [Release files](RELEASE-ASSETS.md) · [Compatibility](COMPATIBILITY.md)

The registry images use the `ghcr.io/p-r-t-r/bom-differ-backend` and `ghcr.io/p-r-t-r/bom-differ-gateway` repositories. Use the OCI digests in the signed [release manifest](MANIFEST.json) to identify the exact images. An offline installation loads them from the archive.

The [customer license](LICENSE) permits customers to use the delivered product for their own activities, including commercial activities. The service requires no online activation or telemetry. Third-party components retain the rights granted by their own licenses. [Third-party notices](THIRD_PARTY_NOTICES.md) · [Security policy](SECURITY.md)
