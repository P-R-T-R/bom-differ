# Установка bom differ v0.3.0

Для прежних версий доступны инструкции по [LAN-поставке v0.2.0](#v020-trusted-lan-zip) и [офлайн-поставке v0.1.0](#v010-offline-package).

## Быстрый запуск

1. Скачайте клиентский ZIP и распакуйте его в отдельный каталог на машине Linux/amd64 с Docker Engine и плагином Docker Compose. При первом запуске Docker загрузит два образа из публичного GHCR без авторизации. [Скачать ZIP v0.3.0](https://github.com/P-R-T-R/bom-differ/releases/download/v0.3.0/bom-differ-0.3.0-linux-amd64.zip)
2. По умолчанию шлюз слушает порт `8080` на всех IPv4-интерфейсах. Если нужен другой порт или адрес, перед запуском скопируйте `.env.example` в `.env` и задайте `BOM_DIFF_CUSTOMER_PORT` или `BOM_DIFF_CUSTOMER_BIND`.
3. Из каталога с `compose.yaml` выполните:

   ```sh
   docker compose up -d
   ```

4. Откройте `http://<IPv4-адрес-сервера>:8080/` с компьютера в доверенной сети. Если меняли порт, укажите его в адресе. Вход в приложение не требуется. Для проверки выберите две тестовые таблицы и нажмите «Сравнить».

При необходимости проверьте контрольные суммы и происхождение скачанных файлов. Манифест выпуска содержит точные идентификаторы обоих образов. [Проверка v0.3.0](RELEASE-VERIFICATION.md#v030-trusted-lan-zip) · [Сеть и безопасность](SECURITY.md)

## Обновление с v0.2.0 и откат

Сохраните каталог v0.2.0, его `.env`, если он есть, и имя работающего проекта Compose. Имя можно увидеть в `docker compose ls`. Распакуйте ZIP v0.3.0 в отдельный каталог и перенесите нужные настройки адреса и порта.

Используйте одно и то же имя проекта при остановке и запуске. Например, если `docker compose ls` показывает имя `bom-differ`, выполните в каталоге v0.2.0 команду `docker compose -p bom-differ down`, а в каталоге v0.3.0 — `docker compose -p bom-differ up -d`. Откройте сервис по прежнему адресу и проверьте сравнение. Для отката остановите v0.3.0 и запустите сохранённую v0.2.0 с тем же именем проекта и прежними настройками.

## Остановка и удаление

В каталоге установленной версии выполните `docker compose down`. Если задавали имя проекта через `-p`, укажите его и при остановке. После остановки можно удалить распакованный каталог, когда он больше не нужен для отката.

---

Ниже приведены инструкции для предыдущих выпусков.

## v0.2.0 trusted-LAN ZIP

Verify the ZIP, corresponding-source supplement and signed ledger using the release-specific verifier. Extract the ZIP into a new directory. Its root contains the production Compose file. Optionally adjust the listening port or bind address in a copy of `.env.example` named `.env`. Docker Engine and Compose must be installed, and first use requires access to the two public GHCR images. [Verification](RELEASE-VERIFICATION.md#v020-trusted-lan-zip)

Run `docker compose up -d` from the extracted directory. From a browser on the same trusted network, open `http://<server-ip>:8080/` using the server address and chosen port. The application opens without credentials. Use `docker compose down` in the same project to remove the containers and network. Keep the prior version's directory and settings for rollback. The ZIP README covers version-specific upgrade and rollback steps.

## v0.1.0 offline package

The offline bundle runs `bom differ` on one Linux amd64 Docker host. It opens two BOM tables, compares quantities by item name, and copies the result for use in a spreadsheet.

The backend and gateway form one ready-to-run product. Install from the verified release archive with Docker and the documented host prerequisites. The customer uses the supplied lifecycle scripts and documented settings. The backend image contains readable Python modules and the browser receives compiled JavaScript. The delivery excludes the private engineering checkout and its build systems. The product license permits use for your own activities, including commercial activities, without limits on users, installations or duration. Operation requires no online activation, license server or telemetry. Third-party components retain the rights granted by their licenses.

### Requirements

Use a local Linux x86-64 Docker Engine with the Docker Compose plugin. The machine needs POSIX shell, GNU Coreutils, OpenSSL, and curl, Docker access for the installer account, and a free IPv4 loopback port. Reserve space for the compressed archive, the extracted third-party sources and both loaded images. Allow at least 3 GiB of free disk space and 512 MiB of RAM for the application. Prepare Docker and these tools before transferring the bundle to an offline host.

The preceding internal candidate was qualified on Alpine Linux 3.24.4 x86-64 with Docker Engine 29.9.3 (containerd store) and Compose 5.7.2, and on Docker Desktop Linux/amd64 Engine 29.9.2 (classic store) and Compose 5.6.1 under Windows Git Bash 5.3.15. Consult the release-specific acceptance record for this archive. Older engines and other architectures have no qualification claim.

### Verify the release before installation

Use the release attestation and independently provisioned Sigstore trust roots to authenticate the checksum record, offline archive, manifest, and image identities. Follow [release verification](RELEASE-VERIFICATION.md) before extracting the archive. The guide inside the sealed 0.1.0 archive contains an earlier OpenPGP verification procedure. The current guide uses the published GitHub Actions attestation.
### Install

1. Obtain the archive and its SHA-256 from your authorized distributor through a trusted channel. Compare the SHA-256 before extracting or running scripts.
2. Extract the archive to a durable directory owned by the installer account and enter that directory. Avoid moving or deleting the directory while the installation is in service.
3. Run the following as the installer account.

   ```sh
   ./verify.sh
   ./init-auth.sh
   ./install.sh
   ./smoke.sh
   ```

4. Open `http://127.0.0.1:18021/` and sign in as `operator`. Pass a username to `./init-auth.sh <username>` to choose another. The generated password is in `$XDG_STATE_HOME/bom-differ/bom-differ-customer/credentials/backend/password`, with `$HOME/.local/state` as the default state home. Read it on the host without copying it to logs. Use an SSH local tunnel if the operator is on another machine.

The service binds only to IPv4 loopback. For remote operation, use an SSH local tunnel with the selected port on both ends. The UI and API accept only `localhost` or `127.0.0.1` with the installed port, and browser requests must stay on those origins. Basic Auth protects UI, assets, and API. The health endpoint reports availability without exposing workbook data. The bundle verifies and loads its two included image archives. Compose uses the verified immutable configuration ID or OCI manifest digest reported by the local Docker image store. Installation uses no registry pull or source build.

### Configuration

The scripts share these environment variables.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BOM_DIFF_CUSTOMER_PORT` | `18021` | Loopback port, 1024 through 65535. |
| `BOM_DIFF_CUSTOMER_PROJECT` | `bom-differ-customer` | Compose project and default credential namespace. |
| `BOM_DIFF_CUSTOMER_STATE_DIR` | `$XDG_STATE_HOME/bom-differ/<project>` | Optional absolute override for externally stored credentials. |
| `BOM_DIFF_CUSTOMER_BACKEND_MEMORY_MB` | `256` | Backend memory in MiB, 128 through 4096. |
| `BOM_DIFF_CUSTOMER_GATEWAY_MEMORY_MB` | `96` | Gateway memory in MiB, 64 through 1024. |
| `BOM_DIFF_CUSTOMER_BACKEND_CPUS` | `0.5` | Backend CPU limit. Use 0.25, 0.5, 1, 2, or 4. |
| `BOM_DIFF_CUSTOMER_GATEWAY_CPUS` | `0.25` | Gateway CPU limit. These same values apply. |

Apply the same settings and installer account for every operation on one installation. A second installation requires a different project and port, with its own credentials. The generated plaintext and Nginx password hash are stored outside the bundle beneath a mode-0700 directory and are read-only mounts inside the containers. Access to Docker is privileged and permits an operator to read runtime files.

The service accepts XLSX, XLS, CSV and TSV up to 10 MiB per file. It uses temporary memory-backed storage for request processing. It keeps no database, comparison history, or uploaded workbooks. Docker rotates container diagnostic logs. The gateway allows one in-flight upload per client address across preview and comparison and limits API request rate. If it returns HTTP 429, wait for the active comparison to finish and retry after at least 5 seconds.

CSV and TSV accept UTF-8 and Windows-1251. Standard Big5 and Windows CP950 codecs remain available for legacy XLS. The optional Big5-HKSCS codec is unavailable. Convert Big5-HKSCS input to XLSX or UTF-8 before comparing it.

To rotate credentials, run `./uninstall.sh` to stop the current stack. Move the full `credentials` directory to a private backup name in the same state directory. Run `./init-auth.sh` with the chosen username, `./install.sh`, and `./smoke.sh` again. If recovery is needed, stop the stack and move the original directory back before reinstalling. Remove the private backup when it is no longer needed.

If the service returns HTTP 503 because the workbook processor is busy, wait for the active preview or comparison to finish before retrying. HTTP 504 indicates the worker reached its processing deadline. Check the input sizes and selected sheets, then retry with a smaller workbook or a smaller sheet. Keep operator credentials and real workbooks out of public support reports.

### Upgrade and rollback

Keep the verified archives and extracted copy of the previous release. Extract and verify the replacement in a separate durable directory, then run its `install.sh` and `smoke.sh` with the same configuration and credentials. A service restart occurs as Compose switches the images. If the checks fail, run the old release's `install.sh` and `smoke.sh` with the same configuration to restore it. Keep copies of both bundles until the change is accepted.

### Uninstall

Run `./uninstall.sh` from an extracted release with the installation's project and state settings. This removes the project's containers and network. It retains the installed images, extracted releases, and credential directory so the account can reinstall or roll back. Review whether any other installation uses those images before removing them. Remove credential files only after retention and reinstall needs have been resolved.

Read `MANIFEST.json` for the exact release, the runtime application's source revision, the platform, and the image identities. The runtime revision identifies the source used to build the images. The separate packaging provenance identifies the release kit work. Read `LICENSE` and `NOTICE` for distribution and license terms.

The delivered backend image includes readable application modules. The gateway image contains the compiled browser application and branding. See `THIRD-PARTY-NOTICES.md` and the inventories under `sbom/` for the components of this release.
