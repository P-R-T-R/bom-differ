# CPython 3.12.16 notices

BOM Differ builds the upstream CPython 3.12.16 source as a shared interpreter using Alpine's system Expat. The build excludes the optional Big5-HKSCS mapping and codec, disables SQLite, ensurepip and interpreter test modules, removes development headers, and strips the installed interpreter and extensions. The Python Software Foundation license and CPython legacy licenses are in `LICENSE.txt`.

`INCORPORATED-LICENSES.rst` preserves the applicable notices from the exact CPython source's license documentation. The `embedded` directory preserves additional native and standard-library notices, including libmpdec, HACL* generated code, KaRaMeL support headers, the curses wrapper, BLAKE2, ElementTree and logging. The Unicode Consortium data notice is in the sibling `unicode` directory. Dynamically linked system libraries retain their own package notices and any corresponding-source or replacement rights described with the release.
