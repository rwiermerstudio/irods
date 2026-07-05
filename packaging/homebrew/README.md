# macOS Homebrew dependency bootstrap

This directory contains the first Homebrew-oriented dependency migration helper for the iRODS macOS/arm64 port.

Run on an Apple Silicon macOS host with Homebrew installed:

```bash
packaging/homebrew/bootstrap-macos-dependencies.sh
```

The script installs the build prerequisites used by the client-first macOS port and prints exact installed versions with `brew list --versions`.

Initial package set:

- `cmake`
- `ninja`
- `boost`
- `openssl@3`
- `curl`
- `libarchive`
- `fmt`
- `spdlog`
- `nlohmann-json`
- `unixodbc`
- `nanodbc`
- `jsoncons`
- `python@3`
- `libpq`

Use the generated Homebrew prefix in CMake configure commands:

```bash
cmake -S . -B build-macos-arm64 -GNinja \
  -DIRODS_USE_SYSTEM_DEPENDENCIES=ON \
  -DIRODS_USE_LIBSYSTEMD=OFF \
  -DCMAKE_PREFIX_PATH="$(brew --prefix)"
```

`IRODS_USE_SYSTEM_DEPENDENCIES=ON` tells `IrodsExternals.cmake` to resolve dependency roots from `CMAKE_PREFIX_PATH`, `HOMEBREW_PREFIX`, Homebrew default prefixes, or system prefixes instead of requiring packages under `/opt/irods-externals`. In this mode, iRODS does not add `irods-externals-*` package dependencies to generated package metadata.
