# Release changes

## v0.2.0 customer distribution

- Start the service from the lightweight ZIP with `docker compose up -d`. Compose retrieves the backend and gateway from public GHCR by digest. Corresponding third-party source is supplied as a separate archive.
- Compare from a browser on the trusted LAN without creating an application account. The gateway defaults to port 8080. [Access and parser limits](SECURITY.md)
- Proprietary backend modules are compiled into native extensions. The gateway serves compiled browser assets. Existing v0.1.0 copies retain the files originally distributed.

## v0.1.0

- Compares XLSX, XLS, CSV and TSV bills of materials. Copy the comparison into a spreadsheet.
- Ships a verified offline bundle with the backend and gateway images, scripts for install and removal, product terms, component inventories and corresponding third-party source.
- Uses an authenticated IPv4 loopback profile. Workbook processing runs in an isolated worker with a 30-second execution deadline and one active job.
- Uses Pydantic Core built with url 2.5.9 and Alpine's GCC runtime. The delivered images exclude the package manager and unused SSL helper.
- Legacy XLS accepts standard Big5 and Windows CP950. Convert Big5-HKSCS input to XLSX or UTF-8 before comparing it.
