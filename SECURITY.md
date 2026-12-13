# Security policy

## Reporting a vulnerability

Sign in to GitHub and [send a private vulnerability report to the maintainers](https://github.com/P-R-T-R/bom-differ/security/advisories/new). Include the version or commit, the affected component, and steps to observe the behavior with synthetic input. Keep workbooks, passwords, private host details and raw logs out of the report. Use public issues only for ordinary bugs and feature requests.

## v0.2.0 trusted LAN

The gateway accepts requests without an application password and binds to all IPv4 interfaces on port 8080 by default. Restrict access to trusted clients and use trusted workbook inputs. Set `BOM_DIFF_CUSTOMER_BIND=127.0.0.1` for local-only use. For access outside a trusted LAN, provide your own network restrictions and an access-controlled HTTPS reverse proxy. The backend has no published host port.

The v0.2.0 review records a residual availability risk from Expat when processing XLSX (CVE-2025-66382). A client that can reach the gateway can occupy the single comparison slot. Upload and expansion limits, a 30-second execution deadline with worker termination, and container resource limits bound exposure. Reassess upon a vendor fix, new applicability information, changes to the images or containment controls, or a wider access profile. [Maintainer advisory](https://github.com/libexpat/libexpat/issues/1076)

## Release 0.1.0

The supported deployment requires authentication and binds to IPv4 loopback. Use an SSH local tunnel for remote operator access. Keep workbook inputs within the documented limits and configure the service using the supplied profile. [Installation and configuration](INSTALL.md)

The XLSX parser uses Expat 2.11.0. The maintainer's report for CVE-2025-66382 remains open. Upload, execution and concurrency limits contain resource consumption. Full impact through this product remains unknown. Review the current maintainer status when evaluating deployment changes. [Expat maintainer status](https://github.com/libexpat/libexpat/issues/1076)
