# Security policy

## Reporting a vulnerability

Sign in to GitHub and [send a private vulnerability report to the maintainers](https://github.com/P-R-T-R/bom-differ/security/advisories/new). Include the version or commit, the affected component, and steps to observe the behavior with synthetic input. Keep workbooks, passwords, private host details and raw logs out of the report. Use public issues only for ordinary bugs and feature requests.

## Release 0.1.0

The supported deployment requires authentication and binds to IPv4 loopback. Use an SSH local tunnel for remote operator access. Keep workbook inputs within the documented limits and configure the service using the supplied profile. [Installation and configuration](INSTALL.md)

The XLSX parser uses Expat 2.11.0. The maintainer's report for CVE-2025-66382 remains open. Upload, execution and concurrency limits contain resource consumption. Full impact through this product remains unknown. Review the current maintainer status when evaluating deployment changes. [Expat maintainer status](https://github.com/libexpat/libexpat/issues/1076)
