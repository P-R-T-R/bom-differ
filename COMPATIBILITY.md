# Host compatibility

## v0.2.0 trusted LAN

The ZIP targets Linux/amd64 with Docker Engine and Compose. First installation requires anonymous access to both GHCR images. RC.2 was exercised on an Alpine Linux/amd64 guest using a staging registry. Windows Edge on a separate LAN peer compared synthetic XLSX files and copied the result over HTTP. The peer could access the gateway but could not connect directly to the backend port. The service remained usable after restart. [Installation](INSTALL.md) · [Security profile](SECURITY.md)

## v0.1.0 offline package

The target is Linux/amd64. Use Docker Engine and the Compose plugin with the host tools listed in [the installation guide](INSTALL.md). The release line was qualified with Alpine Linux 3.24.4, Docker Engine 29.9.3 using the containerd store and Compose 5.7.2. It was also tested with Docker Desktop Linux Engine 29.9.2 using the classic store, Compose 5.6.1 and Windows Git Bash.

The disconnected Linux test host used one vCPU and 6 GiB RAM. An earlier four-vCPU test guest showed a temporary heartbeat pause lasting about 47 seconds. The cause remains unknown.

The comparison supports standard Big5 and CP950 for legacy XLS. Convert Big5-HKSCS files to XLSX or UTF-8 before comparing them. See [the security policy](SECURITY.md) for the supported access profile.
