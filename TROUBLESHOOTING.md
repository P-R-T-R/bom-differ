# Operate and troubleshoot bom differ

Run lifecycle commands from the extracted release directory using the installer account and the same project, port and state directory used during installation. Check the active Docker endpoint and project before making changes, especially on machines with more than one context.

```sh
docker context show
docker context inspect --format '{{.Endpoints.docker.Host}}' "$(docker context show)"
docker compose ls
docker ps --filter "label=com.docker.compose.project=${BOM_DIFF_CUSTOMER_PROJECT:-bom-differ-customer}" --format '{{.Names}} {{.Status}} {{.Ports}}'
curl --noproxy '*' -fsS "http://127.0.0.1:${BOM_DIFF_CUSTOMER_PORT:-18021}/health"
```

Export your chosen `BOM_DIFF_CUSTOMER_*` settings in the same shell before invoking the installer or recovery scripts. Use the accompanying `customer-settings.env.example` as a reference.

Check any `DOCKER_HOST` or `DOCKER_CONTEXT` override locally. Use a project name dedicated to this installation. The public catalog contains reference configuration. Run the scripts supplied in the verified offline archive.

| Symptom | Action |
|---|---|
| Archive or image identity mismatch | Stop. Recheck the archive checksum through the distributor's trusted channel and run `./verify.sh`. An existing version tag with an unexpected digest requires investigation before retrying. |
| Port already allocated | Select a free loopback port using `BOM_DIFF_CUSTOMER_PORT`, export it in the installation shell, and use that value on both ends of any SSH tunnel. |
| HTTP 401 on UI or API | Enter the username and password created by `./init-auth.sh` for this project. The configuration and credential rotation procedure are in [Installation](INSTALL.md). |
| HTTP 403 | Use the configured port and one of the supported loopback hostnames. Open the UI and API under the same origin. |
| HTTP 413 or 429 | Check the 10 MiB per-workbook limit for 413. For 429, finish the active upload and wait at least five seconds before retrying. |
| Health responds but comparison fails | Run `./smoke.sh`. It authenticates and checks the result of a small synthetic comparison. Check that the input format is supported and contains a header and item quantities. |
| HTTP 502 just after restart | Wait for both containers to report healthy, then run `./smoke.sh`. If readiness fails, inspect the status and the affected container's recent diagnostics locally. |
| Upgrade fails | Use the same state and project settings, enter the retained previous release directory, and run `./install.sh` and `./smoke.sh` there. Use synthetic input to verify the result. |

Keep both extracted release directories and their verified offline archives until the upgrade is accepted. For removal, run `./uninstall.sh` from the intended release and check the project filter above. The operator credential directory and local images survive removal. Avoid attaching credentials, environment dumps, workbook contents or raw logs to a support request.
