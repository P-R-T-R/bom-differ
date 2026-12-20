# Безопасность bom differ

## v0.3.0 в доверенной сети

По умолчанию шлюз принимает HTTP-соединения на порту `8080` на всех IPv4-интерфейсах. Любой, кто имеет доступ к порту, может загружать таблицы и запускать сравнения без пароля. HTTP передаёт данные без шифрования. Разрешайте доступ только доверенным пользователям и обрабатывайте файлы из доверенных источников. Для работы только на сервере задайте `BOM_DIFF_CUSTOMER_BIND=127.0.0.1` в `.env`. [Настройка при установке](INSTALL.md)

Прямой доступ из интернета без контроля доступа не поддерживается. Для удалённой работы ограничьте доступ своей сетевой политикой или используйте собственный HTTPS-прокси с аутентификацией. Параметры имени сервера и HTTPS указаны в `README.md` из ZIP.

При обработке XLSX библиотекой Expat сохраняется риск временной недоступности сравнения (CVE-2025-66382). Пока обработчик занят, другие пользователи могут не получить результат сравнения. Обработка ограничена 30 секундами и доступными контейнеру ресурсами. Этот риск принят для точной пары образов из манифеста v0.3.0 при работе в доверенной сети без пароля приложения. Оценка подлежит пересмотру при появлении исправления или новых сведений о влиянии, изменении образов, ограничений обработки либо доступности сервиса из сети. [Манифест v0.3.0](https://github.com/P-R-T-R/bom-differ/releases/download/v0.3.0/MANIFEST.json) · [Сообщение разработчиков Expat](https://github.com/libexpat/libexpat/issues/1076)

## Reporting a vulnerability

Sign in to GitHub and [send a private vulnerability report to the maintainers](https://github.com/P-R-T-R/bom-differ/security/advisories/new). Include the version or commit, the affected component, and steps to observe the behavior with synthetic input. Keep workbooks, passwords, private host details and raw logs out of the report. Use public issues only for ordinary bugs and feature requests.

---

Ниже приведены условия для предыдущих выпусков.

## v0.2.0 trusted LAN

The gateway accepts requests without an application password and binds to all IPv4 interfaces on port 8080 by default. Restrict access to trusted clients and use trusted workbook inputs. Set `BOM_DIFF_CUSTOMER_BIND=127.0.0.1` for local-only use. For access outside a trusted LAN, provide your own network restrictions and an access-controlled HTTPS reverse proxy. The backend has no published host port.

The v0.2.0 review records a residual availability risk from Expat when processing XLSX (CVE-2025-66382). A client that can reach the gateway can occupy the single comparison slot. Upload and expansion limits, a 30-second execution deadline with worker termination, and container resource limits bound exposure. Reassess upon a vendor fix, new applicability information, changes to the images or containment controls, or a wider access profile. [Maintainer advisory](https://github.com/libexpat/libexpat/issues/1076)

## Release 0.1.0

The supported deployment requires authentication and binds to IPv4 loopback. Use an SSH local tunnel for remote operator access. Keep workbook inputs within the documented limits and configure the service using the supplied profile. [Installation and configuration for v0.1.0](INSTALL.md#v010-offline-package)

The XLSX parser uses Expat 2.11.0. At the time of the v0.1.0 release, the maintainer's report for CVE-2025-66382 was open. Upload, execution and concurrency limits contain resource consumption. Full impact through this product remains unknown. Review the current maintainer status when evaluating deployment changes. [Expat maintainer status](https://github.com/libexpat/libexpat/issues/1076)
