# bom differ for Linux

Use these instructions with the approved customer release under the product license. The current repository documents a held evaluation candidate. Run the scripts from the extracted, verified archive, which supplies the release metadata and both images.

The offline bundle runs `bom differ` on one Linux amd64 Docker host. It opens two BOM tables, compares quantities by item name, and copies the result for use in a spreadsheet.

## Requirements

Use a local Linux x86-64 Docker Engine with the Docker Compose plugin. The machine needs POSIX shell, GNU Coreutils, OpenSSL, and curl, Docker access for the installer account, and a free IPv4 loopback port. The default container memory limits total 352 MiB. Allow additional memory for the host and Docker and disk space for the archive, expanded bundle and loaded images. Prepare Docker and these tools before transferring the bundle to an offline host.

Bring a gzip-capable tar extractor. For exact host versions and the separate Linux offline and Docker Desktop browser results, see the [compatibility matrix](COMPATIBILITY.md).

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

## Offline installation

1. Obtain the archive and its SHA-256 from your authorized distributor through a trusted channel. Compare the SHA-256 before extracting or running scripts.
2. Extract the archive to a durable directory owned by the installer account and enter its top-level release directory containing `verify.sh`. Avoid moving or deleting the directory while the installation is in service.
3. Export any custom settings before initializing credentials. Run the following as the installer account.

   ```sh
   ./verify.sh
   ./init-auth.sh
   ./install.sh
   ./smoke.sh
   ```

4. Open `http://127.0.0.1:18021/` and sign in as `operator`. Pass a username to `./init-auth.sh <username>` to choose another. The generated password is in `$XDG_STATE_HOME/bom-differ/bom-differ-customer/credentials/backend/password`, with `$HOME/.local/state` as the default state home. Read it on the host without copying it to logs. Use an SSH local tunnel if the operator is on another machine.

The service binds only to IPv4 loopback. For remote operation, use an SSH local tunnel with the selected port on both ends. The UI and API accept only `localhost` or `127.0.0.1` with the installed port, and browser requests must stay on those origins. Basic Auth protects UI, assets, and API. The health endpoint reports availability without exposing workbook data. The bundle verifies and loads its two included image archives. Compose uses the verified immutable configuration ID or OCI manifest digest reported by the local Docker image store. Installation uses no registry pull or source build.

## Configuration

The scripts read exported environment variables. To use the defaults, run the scripts directly. To change the port, for example, run `export BOM_DIFF_CUSTOMER_PORT=18022` in the same shell first. See the [settings example](customer-settings.env.example).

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

To rotate credentials, run `./uninstall.sh` to stop the current stack. Move the full `credentials` directory to a private backup name in the same state directory. Run `./init-auth.sh` with the chosen username, `./install.sh`, and `./smoke.sh` again. If recovery is needed, stop the stack and move the original directory back before reinstalling. Remove the private backup when it is no longer needed.

## Upgrade and rollback

Keep the verified archives and extracted copy of the previous release. Extract and verify the replacement in a separate durable directory, then run its `install.sh` and `smoke.sh` with the same configuration and credentials. A service restart occurs as Compose switches the images. If the checks fail, run the old release's `install.sh` and `smoke.sh` with the same configuration to restore it. Keep copies of both bundles until the change is accepted.

## Uninstall

Run `./uninstall.sh` from an extracted release with the installation's project and state settings. This removes the project's containers and network. It retains the installed images, extracted releases, and credential directory so the account can reinstall or roll back. Review whether any other installation uses those images before removing them. Remove credential files only after retention and reinstall needs have been resolved.

Read `MANIFEST.json` for the exact release, the runtime application's source revision, the platform, and the image identities. The runtime revision identifies the source used to build the images. The separate packaging provenance identifies the release kit work. Read `LICENSE` and `NOTICE` for distribution and license terms.
