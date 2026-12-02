# Compatibility

| Area | Target configuration |
|---|---|
| Host | Linux on x86-64 (amd64). |
| Container runtime | Local Docker Engine and Docker Compose plugin. The exact qualified combinations are listed below. |
| Host tools | POSIX shell and standard shell utilities, GNU Coreutils, tar with gzip support, OpenSSL, and curl. |
| Local access | IPv4 loopback on port 18021 by default. Choose another free port from 1024 through 65535 if needed. |
| Available resources | The default backend and gateway limits are 256 MiB and 96 MiB. Provision additional host and Docker capacity. |
| Files | XLSX, XLS, CSV, TSV. Each upload is limited to 10 MiB. |
| Browser | A current browser supporting file upload and the Clipboard API. |

Set up the host prerequisites before transferring the package to an offline system. Install the client on the same host or use a local SSH tunnel for browser access from a different machine.

## Qualified environments for 0.1.0-rc.1

| Host and daemon | Verified behavior |
|---|---|
| Isolated Alpine Linux 3.24.4 x86-64 VM, Docker Engine 29.9.3 (containerd image store), Compose 5.7.2 | The VM had no network adapter or source checkout. Both packages arrived on read-only media. A fresh RC.1-only installation and authenticated smoke test passed from an empty store. In a separate lifecycle trial, the operator installed rc.0, upgraded to rc.1, rolled back to rc.0 and removed the project. Authenticated synthetic comparisons passed on all three starts. |
| Windows with Git Bash 5.3.15, Docker Desktop Linux/amd64 Engine 29.9.2 (classic store), Compose 5.6.1 | The final package installed by verified image configuration ID. Authenticated Edge tests at 1200 px and 390 px verified comparison and real clipboard output. The CLI used GNU Coreutils 8.32, OpenSSL 3.5.9, curl 8.23.0 and GNU tar 1.35. |

Docker must be available before offline installation. The archive includes the application images, not an operating system or Docker installer. Older Docker and Compose versions, other host configurations and other CPU architectures have not been qualified. The offline Linux trial postdates the installation notes sealed in the archive.
