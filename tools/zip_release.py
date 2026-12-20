"""Contract for the trusted-LAN ZIP, source supplement and qualified OCI transports."""

import hashlib
import json
import os
import subprocess
import re
import stat
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

VERSION = "0.3.0"
ZIP_VERSIONS = ("0.2.0", VERSION)


def asset_names(version):
    if version not in ZIP_VERSIONS:
        raise ValueError("Unsupported customer ZIP version")
    base = f"bom-differ-{version}-linux-amd64"
    return base + ".zip", base + "-corresponding-source.tar.gz"


PREFIX = f"releases/{VERSION}/"
ZIP, SOURCE = asset_names(VERSION)
RECORDS = {"MANIFEST.json", "SHA256SUMS", "release-qualification.json"}
ROLES = ("backend", "gateway")
HASH = re.compile(r"[0-9a-f]{64}")
REV = re.compile(r"[0-9a-f]{40}")
NOTES = """# Быстрый запуск BOM Differ v0.3.0

1. Скачайте [bom-differ-0.3.0-linux-amd64.zip](https://github.com/P-R-T-R/bom-differ/releases/download/v0.3.0/bom-differ-0.3.0-linux-amd64.zip). Архивы GitHub «Source code» для установки не нужны.
2. Распакуйте ZIP в отдельный каталог на сервере Linux/amd64 с Docker Engine и плагином Docker Compose.
3. При необходимости скопируйте `.env.example` в `.env` и задайте `BOM_DIFF_CUSTOMER_PORT` или `BOM_DIFF_CUSTOMER_BIND`. По умолчанию используются порт 8080 и все IPv4-интерфейсы.
4. В распакованном каталоге выполните `docker compose up -d`.
5. На другом компьютере в доверенной сети откройте `http://<IPv4-адрес-сервера>:8080/`. Если изменили порт, укажите его в адресе. Вход в приложение не требуется.

Для первой загрузки образов нужен доступ к публичному GHCR. Вход в GHCR не требуется.

## Что нового

- Выбирайте две или более позиций результата и объединяйте их вручную, в том числе позиции с разными статусами и несоседние строки.
- Выбирайте название, редактируйте название и описание, проверяйте автоматически рассчитанные количества перед подтверждением.
- Повторно объединяйте группы, просматривайте исходные позиции и разъединяйте группы с восстановлением индивидуальных изменений.
- Позиции со статусом «После объединения» остаются видимыми для редактирования и разъединения. В буфер копируются только позиции со статусами «Добавлено», «Удалено» и «Изменено».

## Обновление и откат

Сохраните каталог v0.2.0, настройки и имя проекта Compose. Остановите старую установку командой `docker compose down` из её каталога с прежним именем проекта, если оно задавалось через `-p`. Распакуйте новый ZIP в отдельный каталог, перенесите совместимые настройки порта и адреса в `.env` при необходимости и запустите `docker compose up -d` с тем же именем проекта. Проверьте доступ и сравнение таблиц.

Для отката остановите новую версию командой `docker compose down` с тем же именем проекта и запустите сохранённую версию из её каталога.

## Проверка и безопасность

При желании проверьте происхождение файла `SHA256SUMS`, скачанного из выпуска. На отдельном компьютере с GitHub CLI выполните:

```sh
gh attestation verify SHA256SUMS --repo P-R-T-R/bom-differ --predicate-type https://github.com/P-R-T-R/bom-differ/release-authorization/v2
```

После успешной проверки сравните SHA-256 скачанного ZIP со строкой для него в проверенном `SHA256SUMS`. Для установки приложения GitHub CLI не требуется. [Проверка комплекта выпуска](https://github.com/P-R-T-R/bom-differ/blob/v0.3.0/RELEASE-VERIFICATION.md)

Для необязательной проверки скачайте файл `bom-differ-0.3.0-linux-amd64.zip.sha256` из этого выпуска и выполните `sha256sum -c bom-differ-0.3.0-linux-amd64.zip.sha256`. Подробности настройки сети, ограничения обработки и сведения о сторонних компонентах приведены в `README.md` внутри ZIP. Для доступа из недоверенной сети используйте собственную защиту доступа.
"""
MAX_ZIP = 32 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checksums(data):
    result = {}
    for line in data.decode("utf-8").splitlines():
        value, sep, path = line.partition("  ")
        require(sep and HASH.fullmatch(value) and path and path not in result, "Invalid checksum ledger")
        result[path] = value
    return result


def pins(manifest, role):
    image = manifest["images"][role]
    name = f"ghcr.io/p-r-t-r/bom-differ-{role}"
    return {f"{name}@{image['manifestDigest']}", f"{name}:{manifest['version']}@{image['manifestDigest']}"}


def revision_time(value):
    """Keep the offset-aware second and the exact decimal fraction without rounding."""
    match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
                         r"(?:\.([0-9]+))?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
                         value if isinstance(value, str) else "")
    require(match and match[3] != "-00:00", "Invalid ruleset revision time or unknown UTC offset")
    return datetime.fromisoformat(match[1] + match[3].replace("Z", "+00:00")), (match[2] or "").rstrip("0")


def check_rule(rule, tag, reviewed=None):
    """The trusted staging identity sees bypass actors. A job token may only see the public revision."""
    require(rule["source_type"] == "Repository" and rule["source"] == "P-R-T-R/bom-differ"
            and rule["target"] == "tag" and rule["enforcement"] == "active"
            and rule["conditions"] == {"ref_name": {"include": ["refs/tags/" + tag], "exclude": []}}
            and {"update", "deletion"} <= {r["type"] for r in rule["rules"]}, "Wrong release tag protection")
    pin = {"id": rule["id"], "updatedAt": rule["updated_at"], "bypassActors": []}
    require(type(pin["id"]) is int and pin["id"] > 0, "Missing ruleset revision")
    observed_time = revision_time(pin["updatedAt"])
    if reviewed is None or "bypass_actors" in rule:
        require(rule.get("bypass_actors") == [], "Unverified or non-empty release ruleset bypass list")
    if reviewed is not None:
        require(reviewed.keys() == pin.keys() and type(reviewed["id"]) is int
                and pin["id"] == reviewed["id"] and reviewed["bypassActors"] == []
                and observed_time == revision_time(reviewed["updatedAt"]),
                "Tag ruleset differs from its administrator-verified revision")
    return pin


def public_json(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate public record field")
        return obj
    return json.loads(data, object_pairs_hook=unique)


def catalog(records, version=VERSION):
    archive, source = asset_names(version)
    manifest = public_json(records["MANIFEST.json"])
    q = public_json(records["release-qualification.json"])
    require(set(q) == {"schemaVersion", "version", "status", "sourceRevision", "archiveSha256", "manifestSha256",
                       "correspondingSourceSha256", "images", "imageArchiveSha256", "qualificationEvidenceSha256",
                       "sealedAcceptanceEvidenceSha256", "materialDecisionSha256", "tagProtection", "securityDisposition"},
            "Unexpected public qualification fields")
    require(set(q["securityDisposition"]) == {"id", "accessProfile", "decision", "evidenceSha256"}
            and set(q["tagProtection"]) == {"id", "updatedAt", "bypassActors"}, "Unexpected public decision fields")
    require(set(manifest) == {"schemaVersion", "version", "platform", "images", "correspondingSource"}
            and set(manifest["correspondingSource"]) == {"name", "sha256"}
            and all(set(i) == {"manifestDigest", "imageId", "reference"} for i in manifest["images"].values()),
            "Unexpected customer manifest fields")
    sums = checksums(records["SHA256SUMS"])
    require(set(sums) == {archive, source, "MANIFEST.json"} and sums["MANIFEST.json"] == digest(records["MANIFEST.json"]),
            "Unexpected stable ZIP checksum ledger")
    require(manifest["version"] == q["version"] == version and manifest["schemaVersion"] == 2
            and manifest["platform"] == "linux/amd64" and set(manifest["images"]) == set(ROLES),
            "Unexpected stable ZIP manifest")
    require(manifest["correspondingSource"]["name"] == source
            and manifest["correspondingSource"]["sha256"] == sums[source], "Corresponding source mismatch")
    for role, image in manifest["images"].items():
        require(all(re.fullmatch(r"sha256:[0-9a-f]{64}", image[k]) for k in ("imageId", "manifestDigest"))
                and image["reference"] in pins(manifest, role), f"Invalid {role} identity")
    require(q["status"] == "QUALIFIED_FOR_OWNER_DISPATCH" and q["schemaVersion"] == 1
            and REV.fullmatch(q["sourceRevision"])
            and q["archiveSha256"] == sums[archive] and q["manifestSha256"] == sums["MANIFEST.json"]
            and q["correspondingSourceSha256"] == sums[source]
            and q["images"] == {r: manifest["images"][r]["manifestDigest"] for r in ROLES},
            "Qualification differs from customer materials")
    require(set(q["imageArchiveSha256"]) == set(ROLES) and all(HASH.fullmatch(v) for v in q["imageArchiveSha256"].values())
            and all(HASH.fullmatch(q[k]) for k in ("qualificationEvidenceSha256", "sealedAcceptanceEvidenceSha256",
                                                    "materialDecisionSha256")), "Missing qualification evidence")
    pin = q["tagProtection"]
    require(type(pin["id"]) is int and pin["id"] > 0 and pin["bypassActors"] == [],
            "Missing reviewed tag ruleset revision")
    revision_time(pin["updatedAt"])
    decision = q["securityDisposition"]
    require(decision["id"] == "CVE-2025-66382" and decision["accessProfile"] == "trusted-lan-no-application-auth"
            and decision["decision"] in {"FIXED", "NOT_AFFECTED", "OWNER_ACCEPTED_RESIDUAL_RISK"}
            and HASH.fullmatch(decision["evidenceSha256"]), "Missing trusted-LAN security decision")
    return manifest, q, sums


def predicate(records, commit, version=VERSION):
    archive, source = asset_names(version)
    manifest, q, sums = catalog(records, version)
    return {
        "schemaVersion": 2, "version": version, "repository": "P-R-T-R/bom-differ", "repositoryId": 1480315618,
        "publishCommit": commit, "runtimeRevision": q["sourceRevision"], "archiveSha256": sums[archive],
        "manifestSha256": sums["MANIFEST.json"], "qualificationSha256": digest(records["release-qualification.json"]),
        "correspondingSource": {"name": source, "sha256": sums[source]},
        "images": {role: {"name": f"ghcr.io/p-r-t-r/bom-differ-{role}", "manifestDigest": image["manifestDigest"],
                          "configDigest": image["imageId"]} for role, image in manifest["images"].items()},
        "approval": {"trigger": "workflow_dispatch", "actorId": 73823083},
    }


def check_zip(path, manifest_bytes, destination=None):
    """Check all names, sizes and embedded hashes before writing any customer files."""
    require(path.stat().st_size <= MAX_ZIP, "ZIP exceeds lightweight package size limit")
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        require(len(members) <= 4096 and sum(m.file_size for m in members) <= 128 * 1024**2, "ZIP exceeds expansion limits")
        names = set()
        files = {}
        for member in members:
            raw = member.filename.removesuffix("/")
            name = PurePosixPath(raw)
            require(name.parts and name.as_posix() == raw and not name.is_absolute() and ".." not in name.parts
                    and "\\" not in raw and ":" not in raw and raw.casefold() not in names,
                    "Ambiguous ZIP entry")
            names.add(raw.casefold())
            mode = stat.S_IFMT(member.external_attr >> 16)
            require(mode in ({0, stat.S_IFDIR} if member.is_dir() else {0, stat.S_IFREG}), "Unsupported ZIP member type")
            if not member.is_dir():
                files[raw] = member
        require({"MANIFEST.json", "SHA256SUMS", "LICENSE", "THIRD-PARTY-NOTICES.md", "README.md",
                 "sbom/backend.cdx.json", "sbom/gateway.cdx.json"} <= files.keys()
                and len(files.keys() & {"compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"}) == 1,
                "ZIP lacks root customer metadata or unique Compose file")
        require(archive.read("MANIFEST.json") == manifest_bytes, "Embedded manifest differs from approved manifest")
        ledger = checksums(archive.read("SHA256SUMS"))
        require(set(ledger) == files.keys() - {"SHA256SUMS"}, "ZIP checksum inventory differs from its contents")
        for name, value in ledger.items():
            require(digest(archive.read(files[name])) == value, f"ZIP checksum mismatch for {name}")
        if destination is not None:
            destination.mkdir(mode=0o700)
            for name, member in files.items():
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as output:
                    output.write(archive.read(member))

def sbom_subjects(zip_path, manifest, transport_hashes):
    subjects = {}
    with zipfile.ZipFile(zip_path) as customer:
        for role in ROLES:
            doc = json.loads(customer.read(f"sbom/{role}.cdx.json"))
            component = doc["metadata"]["component"]
            require(doc["bomFormat"] == "CycloneDX" and doc["components"], f"Missing {role} inventory")
            def values(field, key, name, value):
                return [p[value] for p in component[field] if p[key] == name]
            config = values("properties", "name", "bom-differ:docker-config-id", "value")
            archive = values("hashes", "alg", "SHA-256", "content")
            require(config == [manifest["images"][role]["imageId"]] and archive == [transport_hashes[role]],
                    f"{role} SBOM configuration or archive identity differs")
            declared = values("properties", "name", "bom-differ:oci-manifest", "value")
            expected = manifest["images"][role]["manifestDigest"]
            subjects[role] = {"sbomManifestDigests": declared, "expectedManifestDigest": expected,
                              "matches": declared == [expected]}
    return subjects


def check_sbom_subjects(zip_path, manifest, transport_hashes):
    for role, subject in sbom_subjects(zip_path, manifest, transport_hashes).items():
        require(subject["matches"], f"{role} SBOM names a different OCI manifest; hold upload")


def check_compose(directory, manifest):
    files = [path for path in directory.iterdir() if path.name in {"compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"}]
    require(len(files) == 1 and not (directory / ".env").exists() and not (directory / "release.env").exists(),
            "Use one root Compose file with defaults")
    env = {k: os.environ[k] for k in ("PATH", "HOME", "SYSTEMROOT", "USERPROFILE") if k in os.environ}
    raw = subprocess.check_output(["docker", "compose", "-p", "bom-zip-check", "-f", str(files[0]),
                                   "config", "--format", "json"], cwd=directory, env=env, timeout=30)
    config = json.loads(raw)
    require(set(config["services"]) == set(ROLES), "Expected only backend and gateway")
    for role, service in config["services"].items():
        require(service["image"] in pins(manifest, role) and not service.get("build")
                and service.get("pull_policy") != "never" and not service.get("privileged")
                and not service.get("network_mode") and not service.get("devices")
                and service.get("read_only") and "ALL" in service.get("cap_drop", [])
                and not service.get("cap_add") and not service.get("container_name"),
                f"Unsafe or unpinned {role} configuration")
        for mount in service.get("volumes", []):
            require(mount["type"] == "bind" and mount.get("read_only") is True
                    and Path(mount["source"]).resolve().is_relative_to(directory.resolve()),
                    "Only read-only package-local bind mounts are supported")
    backend, gateway = (config["services"][r] for r in ROLES)
    require(not backend.get("ports") and backend.get("networks") and
            all(config["networks"][n].get("internal") for n in backend["networks"]), "Backend is not isolated")
    ports = gateway["ports"]
    require(len(ports) == 1 and ports[0].get("host_ip", "0.0.0.0") == "0.0.0.0"
            and ports[0].get("protocol", "tcp") == "tcp" and str(ports[0]["published"]).isdigit()
            and 0 < int(ports[0]["published"]) <= 65535, "Expected a single LAN gateway listener")
    return int(ports[0]["published"])
