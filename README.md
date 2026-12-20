# bom differ

## Быстрый запуск v0.3.0

Скачайте клиентский ZIP и распакуйте его в отдельный каталог на машине Linux/amd64 с Docker Engine и Docker Compose. Для первой загрузки двух образов нужен доступ к публичному GHCR. [Скачать ZIP v0.3.0](https://github.com/P-R-T-R/bom-differ/releases/download/v0.3.0/bom-differ-0.3.0-linux-amd64.zip) · [Проверить файлы выпуска](RELEASE-VERIFICATION.md#v030-trusted-lan-zip)

Из каталога с `compose.yaml` выполните:

```sh
docker compose up -d
```

С другого компьютера в доверенной сети откройте `http://<IPv4-адрес-сервера>:8080/`. Вход в приложение не требуется. По умолчанию порт доступен на всех IPv4-интерфейсах. Чтобы изменить адрес или порт до запуска, скопируйте `.env.example` в `.env` и задайте `BOM_DIFF_CUSTOMER_BIND` или `BOM_DIFF_CUSTOMER_PORT`. Ограничьте доступ к порту доверенными пользователями.

Загрузите две ведомости в формате XLSX, XLS, CSV или TSV и нажмите «Сравнить». В v0.3.0 можно редактировать и объединять позиции, проверять состав групп и копировать изменения в электронную таблицу. Порядок обновления с v0.2.0 и отката приведён в инструкции по установке. [Установка и откат](INSTALL.md) · [Безопасность](SECURITY.md) · [Выпуск v0.3.0](https://github.com/P-R-T-R/bom-differ/releases/tag/v0.3.0)

## Архив выпусков

### v0.2.0 trusted-LAN distribution

The v0.2.0 package format is a lightweight Linux/amd64 ZIP. Extract it and run `docker compose up -d` from its root on the customer server. Open `http://<server-ip>:8080/` from the trusted LAN. Compose pulls the backend and gateway from public GHCR by digest. The gateway serves the trusted local network without an application password. Follow the ZIP's README for port and bind settings, updates, rollback, and removal. Access outside that trusted network requires customer-managed controls. [Version-specific integrity checks](RELEASE-VERIFICATION.md#v020-trusted-lan-zip)

### v0.1.0 offline distribution (архив)

Compare two bills of materials by item name and copy the result into a spreadsheet. Each workbook can be XLSX, XLS, CSV or TSV and up to 10 MiB. The result shows added and removed items, old and new quantities, and the difference.

The Linux/amd64 offline archive supplies both images, Compose, configuration, lifecycle scripts, an adopted product license and corresponding third-party sources. The backend contains readable Python modules, and the gateway serves compiled browser JavaScript. The service runs locally with authentication and binds to an IPv4 loopback address.

Start with the [installation and rollback instructions](INSTALL.md#v010-offline-package). Verify the release attestation and both checksums before using the archive. See [release verification](RELEASE-VERIFICATION.md). [Release downloads](https://github.com/P-R-T-R/bom-differ/releases/tag/v0.1.0) · [Release files](RELEASE-ASSETS.md) · [Compatibility](COMPATIBILITY.md)

The registry images use the `ghcr.io/p-r-t-r/bom-differ-backend` and `ghcr.io/p-r-t-r/bom-differ-gateway` repositories. Use the OCI digests in the verified [release manifest](MANIFEST.json) to identify the exact images. An offline installation loads them from the archive.

The [customer license](LICENSE) permits customers to use the delivered product for their own activities, including commercial activities. The service requires no online activation or telemetry. Third-party components retain the rights granted by their own licenses. [Third-party notices](THIRD_PARTY_NOTICES.md) · [Security policy](SECURITY.md)
