# Changes in 0.1.0

- Compares XLSX, XLS, CSV and TSV bills of materials. Copy the comparison into a spreadsheet.
- Ships a verified offline bundle with the backend and gateway images, scripts for install and removal, product terms, component inventories and corresponding third-party source.
- Uses an authenticated IPv4 loopback profile. Workbook processing runs in an isolated worker with a 30-second execution deadline and one active job.
- Uses Pydantic Core built with url 2.5.9 and Alpine's GCC runtime. The delivered images exclude the package manager and unused SSL helper.
- Legacy XLS accepts standard Big5 and Windows CP950. Convert Big5-HKSCS input to XLSX or UTF-8 before comparing it.
