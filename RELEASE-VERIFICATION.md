# Проверка выпуска bom differ

## v0.3.0 trusted-LAN ZIP

Скачайте девять файлов выпуска в чистый каталог `download`: клиентский ZIP, отдельный архив исходников сторонних компонентов, оба файла `.sha256`, `MANIFEST.json`, `SHA256SUMS`, `release-qualification.json`, `release.sigstore.jsonl` и `trusted-root.jsonl`. [Файлы v0.3.0](https://github.com/P-R-T-R/bom-differ/releases/tag/v0.3.0)

На доверенном компьютере с Git, Python 3.11+ и GitHub CLI получите проверяющие модули из аннотированного тега и независимо загрузите корни доверия Sigstore.

```sh
set -eu
git init -q verifier
git -C verifier fetch --depth=1 https://github.com/P-R-T-R/bom-differ.git refs/tags/v0.3.0
test "$(git -C verifier cat-file -t FETCH_HEAD)" = tag
commit=$(git -C verifier rev-parse 'FETCH_HEAD^{commit}')
mkdir -p tools
for module in verify_offline zip_release; do
  git -C verifier show "$commit:tools/$module.py" > "tools/$module.py"
done
gh attestation trusted-root > independent-root.jsonl
python3 tools/verify_offline.py --directory ./download --trusted-root ./independent-root.jsonl --workflow-commit "$commit"
```

Для автономной проверки перенесите каталог `download`, оба модуля, полный идентификатор коммита и отдельно полученный `independent-root.jsonl` на машину с Python и GitHub CLI. Выполните последнюю команду с этим идентификатором в переменной `commit`. Проверка связывает подписанный `SHA256SUMS` с точным выпуском, двумя образами, клиентским ZIP и архивом сторонних компонентов.

## Архивная офлайн-поставка v0.1.0

The public release includes the Linux/amd64 archive, `MANIFEST.json`, `SHA256SUMS`, `release-qualification.json` and `release.sigstore.jsonl`. Its GitHub Actions attestation signs the checksum record and identifies the publication workflow and release decision. The checksum record binds the archive and manifest. The manifest identifies both image manifests.

On a connected preparation computer, install GitHub CLI with `gh attestation verify` and `gh attestation trusted-root`, Git, Python 3.11 or later, and curl. Obtain the approved `v0.1.0` public tag and this guide through GitHub. Separately obtain a fresh Sigstore trusted-root file with `gh attestation trusted-root`. Transfer this trusted root by your approved trusted-media process. A copy of the publisher's root is included for inspection.

Download the release assets into a new directory. Independently resolve the published tag to a commit on the public repository. Extract the verifier directly from that checked tag, and transfer it, the full 40-character commit ID, the trusted root, Python, GitHub CLI, and release files to the offline host.

```sh
set -eu
git init -q release-tag
git -C release-tag fetch -q --depth=1 https://github.com/P-R-T-R/bom-differ.git refs/tags/v0.1.0
git -C release-tag rev-parse 'FETCH_HEAD^{commit}'
mkdir -p tools
git -C release-tag show 'FETCH_HEAD:tools/verify_offline.py' > tools/verify_offline.py
gh attestation trusted-root > independently-obtained-trusted-root.jsonl
```

In the offline environment, set `workflow_commit` to the complete commit ID printed above. Place the independently obtained trusted-root file outside the release download directory and run the verifier from this repository's public release documentation.

```sh
python3 tools/verify_offline.py --directory ./download \
  --trusted-root ./independently-obtained-trusted-root.jsonl \
  --workflow-commit "$workflow_commit"
```

The verifier requires a GitHub-hosted run of `P-R-T-R/bom-differ/.github/workflows/publish.yml` at that exact public main commit. It verifies the Sigstore signature and transparency evidence using the supplied roots, checks the numeric GitHub repository identifier, and matches the attested decision to the archive, manifest, and both image identities. It stops on missing or inconsistent data.

After verification succeeds, transfer or retain the archive on the offline Docker host and follow [installation and rollback instructions](INSTALL.md). Refresh the independently obtained roots when importing newly signed material. An offline root cannot report revocations that occur after the root was obtained. [GitHub offline attestation verification](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline)

## v0.2.0 trusted-LAN ZIP

Download all nine assets from release v0.2.0 into a clean directory: the Linux/amd64 ZIP, the separate corresponding-source tarball, their two `.sha256` files, `MANIFEST.json`, `SHA256SUMS`, `release-qualification.json`, `release.sigstore.jsonl`, and `trusted-root.jsonl`. The external signed ledger covers the ZIP, corresponding sources and manifest. Inside the ZIP a second checksum ledger covers the extracted customer files, including both SBOMs.

On a trusted connected machine fetch the public annotated tag, peel it to its commit, and obtain an independent Sigstore trust root. Transfer both verifier modules, that commit ID, the independently obtained roots, and the nine release files to the verifying machine. Run the same command with the received paths and trusted commit. Python 3.11+ and GitHub CLI with offline attestation verification are required.

```sh
set -eu
git init -q verifier
git -C verifier fetch --depth=1 https://github.com/P-R-T-R/bom-differ.git refs/tags/v0.2.0
commit=$(git -C verifier rev-parse 'FETCH_HEAD^{commit}')
mkdir -p tools
for module in verify_offline zip_release; do
  git -C verifier show "$commit:tools/$module.py" > "tools/$module.py"
done
gh attestation trusted-root > independent-root.jsonl
python3 tools/verify_offline.py --directory ./download --trusted-root ./independent-root.jsonl --workflow-commit "$commit"
```

The version-2 attestation binds the approved ZIP and separate corresponding sources to both OCI manifests, configuration IDs, the public workflow commit and its private qualification evidence digests. First installation of the lightweight ZIP needs public registry access. The customer README inside the ZIP describes ordinary Compose startup.
