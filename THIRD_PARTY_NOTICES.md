# Third-party notices for bom differ 0.1.0

This notice applies to the Linux/amd64 release identified by the following immutable image manifests and source revision.

| Image | OCI manifest digest |
| --- | --- |
| Backend | `sha256:a6daa6bd6ebbbf44e8912f3d2596a08baeb76caae2da460e2e6669b21d3b5a4f` |
| Gateway | `sha256:b7cac3443782740315bed6e2696a4fc4c50a6100a9b2137c063bbd31f4366888` |

The product was built from revision `9fc59d74951c3b662c334acffd0d47e2e163e5c4`. The product license and ownership notice apply to original bom differ materials. Third-party components retain their applicable licenses and copyright notices. Their terms and mandatory exceptions take precedence for those components.

## Component records

Paths are relative to the directory containing `MANIFEST.json`.

| Record | Location |
| --- | --- |
| Backend and gateway inventories | Backend SBOM (`sbom/backend.cdx.json`) and gateway SBOM (`sbom/gateway.cdx.json`) |
| Rust dependencies of pydantic-core | pydantic-core SBOM (`sbom/pydantic-core.cdx.json`) |
| Alpine package versions and declarations | Backend package notices (`third-party/backend-alpine-package-notices.json`) and gateway package notices (`third-party/gateway-alpine-package-notices.json`) |
| License texts and attributions | License materials (`third-party/license-texts/`) |
| Corresponding third-party source, patches and build materials | Source collection (`third-party/corresponding-source.tar.gz`) |

Consult the versioned SBOMs and package notices for the exact distributed components. The pydantic-core 2.50.5 native extension is built from the upstream source with the supplied patch that updates url to 2.5.9 and form_urlencoded to 1.2.3. The accompanying CycloneDX record lists 101 Rust components, including build dependencies. Both updated components are licensed under MIT OR Apache-2.0. Their source archives, license texts and attribution are included in the source collection and license materials.

The backend and gateway use the Alpine `libgcc` 15.2.0-r5 runtime. The source collection includes the GCC 15.2.0 source, Alpine recipe, patches and applicable notices. The source collection also includes Alpine source and build materials, CPython build instructions, and local replacement instructions for GDBM and GeoIP.

The gateway includes nginx and a browser bundle using React, React DOM and Scheduler. Consult the gateway SBOM for exact versions and the bundled license materials for their terms. The gateway uses locally available system fonts. The product logo and favicon are supplied under the product's own terms.

The images include BusyBox under the license identified in their Alpine package notices. The third-party source collection is delivered with the product and is covered by the release checksums. Third-party rights to modify, replace, relink, reverse engineer for debugging modifications, and redistribute apply to the extent required by each applicable license.

## Additional attributions

This software is based in part on the work of the FreeType Team and on the work of the Independent JPEG Group. The per-origin Alpine index in `third-party/alpine-license-index.json` identifies the copyright, permission, patent and other notices for the installed packages. The corresponding texts are under `third-party/license-texts/alpine/`.

The browser bundle includes Vite 8.4.0 module-preload code and Rolldown 1.3.4 runtime helpers. The Rolldown notices include attribution for esbuild. The native Python extension includes parts of Rust 1.96.1's standard library. See the accompanying Rust standard-library copyright, compiler-builtins and license files. CPython and idna include Unicode tables. Additional CPython, Unicode and Python dependency notices accompany the backend under `third-party/license-texts/backend/`.

The delivered CPython build excludes the optional Big5-HKSCS codec and its mapping table. The corresponding-source materials include the sanitized CPython sources, their provenance and reproduction instructions. Standard Big5 and Windows CP950 remain available.
