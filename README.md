# bom differ

Compare two bills of materials by item name. The result shows added and removed items, the old and new quantities, and the difference. Copy the result into a spreadsheet. Each input can be an XLSX, XLS, CSV or TSV file up to 10 MiB. Macro-enabled XLSM files are unsupported.

## Availability

This repository contains the operator guides, configuration and lifecycle scripts. The first customer release is pending. The manifest and checksums identify the Linux/amd64 evaluation candidate `0.1.0-rc.1`. Its images and offline archive have not been released.

## Customer delivery

The backend and gateway form one ready-to-run product. An approved release supplies both images, runtime configuration, lifecycle scripts, operator guides, checksums, verification information, the product license and required third-party materials. Customers install the prebuilt release without compiling dependencies or cloning the private engineering repository. The backend image contains readable Python modules. The gateway serves compiled browser JavaScript.

## Installation

For an authorized release, start with the [offline installation guide](INSTALL.md). Run the scripts inside the verified release archive, which includes the two prebuilt images and their metadata. The service requires operator credentials and listens on IPv4 loopback. It processes workbooks for the current request and keeps no comparison history.

- [Tested hosts, runtime versions and browser checks](COMPATIBILITY.md)
- [Configuration, upgrade, rollback and removal](INSTALL.md#configuration)
- [Status and troubleshooting](TROUBLESHOOTING.md)
- [Release assets and checksums](RELEASE-ASSETS.md)
- [Changelog](CHANGELOG.md) and [security reporting](SECURITY.md)

## Licensing

Copyright (c) 2026 P-R-T-R-AI. The customer may operate the delivered product for its own activities, including commercial activities, change documented settings and run the supplied scripts as delivered. The license has no user-count, installation-count or time limits. Operation requires no online activation, license server or telemetry. Redistribution, resale and derivative products based on the proprietary application require written permission. The owner retains the proprietary source and reserves changes to it. Delivery grants no ownership or access to the private engineering repository or the publisher's systems. Third-party software and its source materials retain the rights granted by their own licenses. See the [current product license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
