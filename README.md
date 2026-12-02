# bom differ

Compare two bills of materials by item name. The result shows added and removed items, the old and new quantities, and the difference. Copy the result into a spreadsheet. Each input can be an XLSX, XLS, CSV or TSV file up to 10 MiB. Macro-enabled XLSM files are unsupported.

## Availability

This repository contains the operator guides, configuration and lifecycle scripts. The first customer release is pending. The manifest and checksums identify the Linux/amd64 evaluation candidate `0.1.0-rc.1`. Its images and offline archive have not been released.

## Installation

For an authorized release, start with the [offline installation guide](INSTALL.md). Run the scripts inside the verified release archive, which includes the two prebuilt images and their metadata. The service requires operator credentials and listens on IPv4 loopback. It processes workbooks for the current request and keeps no comparison history.

- [Tested hosts, runtime versions and browser checks](COMPATIBILITY.md)
- [Configuration, upgrade, rollback and removal](INSTALL.md#configuration)
- [Status and troubleshooting](TROUBLESHOOTING.md)
- [Release assets and checksums](RELEASE-ASSETS.md)
- [Changelog](CHANGELOG.md) and [security reporting](SECURITY.md)

## Licensing

Copyright (c) 2026 P-R-T-R-AI. The product and its original installation scripts, configuration and documentation are proprietary. Installation and operation require prior written permission from the rights holder. An authorized customer should consult its written permission for permitted uses of the application and any copying or adaptation of deployment materials. The presence of files here grants no additional customer rights. Third-party components retain the permissions and obligations of their own licenses. See the [product license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
