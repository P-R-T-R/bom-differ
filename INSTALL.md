# bom differ for Linux

The offline bundle runs `bom differ` on one Linux amd64 Docker host. It opens two BOM tables, compares quantities by item name, and copies the result for use in a spreadsheet.

The backend and gateway form one ready-to-run product. Install from the verified release archive with Docker and the documented host prerequisites. The customer uses the supplied lifecycle scripts and documented settings. The backend image contains readable Python modules and the browser receives compiled JavaScript. The delivery excludes the private engineering checkout and its build systems. The product license permits use for your own activities, including commercial activities, without limits on users, installations or duration. Operation requires no online activation, license server or telemetry. Third-party components retain the rights granted by their licenses.

## Requirements

Use a local Linux x86-64 Docker Engine with the Docker Compose plugin. The machine needs POSIX shell, GNU Coreutils, OpenSSL, and curl, Docker access for the installer account, and a free IPv4 loopback port. Reserve space for the compressed archive, the extracted third-party sources and both loaded images. Allow at least 3 GiB of free disk space and 512 MiB of RAM for the application. Prepare Docker and these tools before transferring the bundle to an offline host.

The preceding internal candidate was qualified on Alpine Linux 3.24.4 x86-64 with Docker Engine 29.9.3 (containerd store) and Compose 5.7.2, and on Docker Desktop Linux/amd64 Engine 29.9.2 (classic store) and Compose 5.6.1 under Windows Git Bash 5.3.15. Consult the release-specific acceptance record for this archive. Older engines and other architectures have no qualification claim.

## Verify a signed public release

On the connected transfer computer, install Git, GnuPG, curl and GNU sha256sum. Obtain the release tag and the full signing-subkey and primary fingerprints through your independently authenticated publisher channel. For example, use the fingerprints on the signed delivery document you received separately. Set `tag`, `signing_fpr` and `primary_fpr` to those exact values. Use uppercase fingerprints without spaces. Run the following in a fresh directory containing the downloaded offline archive and its MANIFEST.json.

```sh
set -eu
export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"
curl -fsSLo publisher.asc https://github.com/P-R-T-R.gpg
gpg --batch --import publisher.asc
git init -q catalog
git -C catalog fetch -q --depth=1 https://github.com/P-R-T-R/bom-differ.git "refs/tags/$tag"
git -C catalog -c gpg.format=openpgp -c gpg.program=gpg verify-commit --raw FETCH_HEAD 2>signer.status
awk -v signer="$signing_fpr" -v primary="$primary_fpr" '
  $1=="[GNUPG:]" && $2=="GOODSIG" {good=1}
  $1=="[GNUPG:]" && $2=="VALIDSIG" {valid++; matchkey=($3==signer && $NF==primary)}
  $1=="[GNUPG:]" && $2 ~ /^(EXPKEYSIG|REVKEYSIG|EXPSIG|BADSIG|ERRSIG|KEYEXPIRED|SIGEXPIRED)$/ {bad=1}
  END {exit !(good && valid==1 && matchkey && !bad)}
' signer.status
git -C catalog show FETCH_HEAD:SHA256SUMS > signed-sums
archive="bom-differ-${tag#v}-linux-amd64.tar.gz"
awk -v archive="$archive" 'NF==2 && length($1)==64 && $1 ~ /^[0-9a-f]+$/ {
  if ($2==archive) a++; else if ($2=="MANIFEST.json") m++; else exit 1; next
} {exit 1} END {if (a!=1 || m!=1 || NR!=2) exit 1}' signed-sums
sha256sum --check --strict signed-sums
```

Continue only after both files pass. Transfer the verified archive and checksum record to the offline host. A customer only needs public key material.

## Install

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

## Configuration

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

## Upgrade and rollback

Keep the verified archives and extracted copy of the previous release. Extract and verify the replacement in a separate durable directory, then run its `install.sh` and `smoke.sh` with the same configuration and credentials. A service restart occurs as Compose switches the images. If the checks fail, run the old release's `install.sh` and `smoke.sh` with the same configuration to restore it. Keep copies of both bundles until the change is accepted.

## Uninstall

Run `./uninstall.sh` from an extracted release with the installation's project and state settings. This removes the project's containers and network. It retains the installed images, extracted releases, and credential directory so the account can reinstall or roll back. Review whether any other installation uses those images before removing them. Remove credential files only after retention and reinstall needs have been resolved.

Read `MANIFEST.json` for the exact release, the runtime application's source revision, the platform, and the image identities. The runtime revision identifies the source used to build the images. The separate packaging provenance identifies the release kit work. Read `LICENSE` and `NOTICE` for distribution and license terms.

The delivered backend image includes readable application modules. The gateway image contains the compiled browser application and branding. See `THIRD-PARTY-NOTICES.md` and the inventories under `sbom/` for the components of this release.
