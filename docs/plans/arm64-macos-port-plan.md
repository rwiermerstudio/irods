---
title: "iRODS arm64 and macOS Port Plan"
artifact_type: plan
themes:
  - irods
  - arm64
  - macos
status: active
sensitivity: public
created: 2026-07-04
updated: 2026-07-04
related_artifacts: []
summary: "Implementation plan for making the iRODS fork build, package, and run on arm64, starting with Apple Silicon macOS."
---

# iRODS arm64 and macOS Port Plan

## Goal

Create a maintained fork of `irods/irods` that can build and run on arm64 architecture, with Apple Silicon macOS as the first required target.

The practical first milestone should be:

1. Build and run the iCommands and core client libraries natively on macOS arm64.
2. Package the result in a macOS-friendly form, preferably Homebrew first and CPack TGZ as a secondary artifact.
3. Run the client test subset against a Linux iRODS server in CI and on a local Apple Silicon machine.
4. Incrementally expand support to server-side components where POSIX/Linux assumptions can be cleanly abstracted.

## Current repository observations

The upstream repository is primarily Linux-oriented.

Important source facts from this checkout:

- The top-level `CMakeLists.txt` sets Linux linker flags such as `-Wl,--export-dynamic`, `-Wl,--enable-new-dtags`, `-Wl,--as-needed`, `-Wl,-z,defs`, `-Wl,--gc-sections`, and `-Wl,-z,combreloc` before platform branching exists.
- `CMakeLists.txt` includes `IrodsCPackPlatform` unconditionally and sets `IRODS_PLATFORM_STRING` to `linux_platform`.
- `cmake/Modules/IrodsCPackPlatform.cmake` detects Linux distributions via `scripts/irods/distro_distill.py` and only chooses DEB, RPM, or TGZ for Linux distribution types.
- `cmake/Modules/IrodsExternals.cmake` assumes iRODS externals under `/opt/irods-externals` and declares package dependencies named like `irods-externals-boost1.81.0-2`.
- `cmake/Modules/IrodsCXXCompiler.cmake` defaults to the iRODS-provided clang external package `clang16.0.6-0` when `IRODS_BUILD_WITH_CLANG` is enabled.
- `find_package(systemd)` is optional unless `IRODS_USE_LIBSYSTEMD` is explicitly enabled, which is good for macOS, but all systemd-specific install/runtime behavior needs an audit.
- Packaging currently creates iRODS components (`irods-runtime`, `irods-icommands`, `irods-server`, `irods-dev`, database plugins) with Linux package assumptions.

## Target support matrix

### Tier 1: macOS arm64 client support

- Architecture: `arm64` / Apple Silicon.
- OS: current supported macOS releases on arm64.
- Compiler: Apple Clang from Xcode Command Line Tools, or Homebrew LLVM if required.
- Scope: client libraries, iCommands, developer headers, runtime config needed by client tooling.
- Package: Homebrew formula, plus optional CPack TGZ.
- CI: GitHub Actions `macos-14` or newer arm64 runner when available; otherwise self-hosted Apple Silicon runner.

### Tier 2: Linux arm64 support

- Architecture: `aarch64` / `arm64`.
- OS: Ubuntu arm64 first, then RPM-based distributions if needed.
- Compiler: distro GCC/Clang or iRODS externals rebuilt for arm64.
- Scope: full server and client if dependency packages can be produced.
- Package: DEB first; RPM later.

### Tier 3: macOS arm64 server support

- Treat as experimental until the client port is stable.
- Replace or abstract Linux-specific assumptions around service management, filesystem layout, PAM/auth, database plugins, process supervision, and packaging.

## Porting strategy

Do not start by trying to make the complete Linux server packaging work on macOS. Split the work into smaller targets:

1. Make platform detection and compiler/linker flags portable.
2. Make dependencies available without `/opt/irods-externals`.
3. Build libraries and iCommands on macOS arm64.
4. Run iCommands against a known-good Linux iRODS server.
5. Add packaging and CI.
6. Expand server support only after the client surface is reliable.

## Phase 0 - Baseline and branch hygiene

1. Keep `upstream` pointing at `https://github.com/irods/irods.git` and `origin` pointing at this fork.
2. Create feature branches off `main` with focused names, for example:
   - `port/platform-abstraction`
   - `port/macos-arm64-client-build`
   - `packaging/homebrew-icommands`
3. Add a small `docs/ports/` or `docs/plans/` index as porting documents grow.
4. Record every confirmed failure with:
   - host OS and architecture,
   - compiler and CMake versions,
   - exact CMake configure line,
   - first compiler/linker error,
   - whether it affects client-only, server-only, packaging-only, or all builds.

Deliverable: reproducible baseline failure log from a real Apple Silicon machine and from an arm64 Linux host or container.

## Phase 1 - CMake platform abstraction

### 1.1 Add first-class platform variables

Introduce an iRODS platform module that sets these values early:

- `IRODS_HOST_SYSTEM_NAME`: `Linux`, `Darwin`, etc.
- `IRODS_HOST_PROCESSOR`: normalized `x86_64`, `arm64`, `aarch64`, etc.
- `IRODS_IS_LINUX`, `IRODS_IS_MACOS`, `IRODS_IS_ARM64`.
- `IRODS_PLATFORM_STRING`: `linux_platform` on Linux, `macos_platform` on macOS.

Keep `linux_platform` unchanged for compatibility, but stop hardcoding it in the top-level `CMakeLists.txt`.

### 1.2 Gate linker flags by platform and linker capability

Move Linux ELF linker flags behind Linux checks or `check_linker_flag()` probes.

Likely mapping:

- Linux only:
  - `-Wl,--export-dynamic`
  - `-Wl,--enable-new-dtags`
  - `-Wl,--as-needed`
  - `-Wl,-z,defs`
  - `-Wl,--gc-sections`
  - `-Wl,-z,combreloc`
- macOS alternatives:
  - export dynamic symbols only when needed via Darwin-supported options.
  - use `@rpath`, `@loader_path`, and CMake install-name settings instead of ELF RUNPATH assumptions.
  - avoid `-z`, `--as-needed`, and GNU ld-only options.

### 1.3 Make CPack optional or platform-specific

Refactor `IrodsCPackPlatform.cmake` so Linux distribution detection is not required on Darwin.

For macOS:

- default `CPACK_GENERATOR` to `TGZ` for early artifacts;
- do not call `distro_distill.py`;
- avoid DEB/RPM-specific dependency metadata;
- leave Homebrew packaging outside CPack at first.

Deliverable: `cmake -S . -B build` reaches dependency discovery on macOS instead of failing on Linux-only CPack/platform logic.

## Phase 2 - Dependency strategy

The biggest porting risk is not iRODS source code itself; it is how dependencies are supplied.

### 2.1 Separate dependency lookup from iRODS externals packages

Current logic assumes exact directories under `/opt/irods-externals`, for example:

- `boost1.81.0-2`
- `nanodbc2.13.0-3`
- `jsoncons0.178.0-0`
- `clang16.0.6-0`

Add an option such as:

```cmake
option(IRODS_USE_SYSTEM_DEPENDENCIES "Use system/Homebrew dependencies instead of iRODS externals packages" OFF)
```

When enabled on macOS:

- use `find_package(Boost ...)`, `find_package(nanodbc ...)`, `find_package(nlohmann_json ...)`, `find_package(fmt ...)`, `find_package(spdlog ...)`, `find_package(LibArchive ...)`, `find_package(CURL ...)`, and `find_package(OpenSSL ...)` from Homebrew/system paths;
- skip adding `irods-externals-*` package dependencies;
- allow `CMAKE_PREFIX_PATH` to point to Homebrew prefixes such as `/opt/homebrew`.

### 2.2 Decide whether to port `irods/externals`

For macOS client support, prefer Homebrew dependencies first. Porting `irods/externals` to arm64/macOS is a larger workstream and should only be done if Homebrew dependencies are insufficient or if reproducibility requires iRODS-owned dependency packages.

For Linux arm64 full-server support, build or obtain arm64 versions of the iRODS externals packages. This likely requires parallel work in `irods/externals`.

### 2.3 Homebrew dependency candidate list

Initial Homebrew packages to evaluate:

```text
cmake
ninja
boost
openssl@3
curl
libarchive
fmt
spdlog
nlohmann-json
unixodbc
nanodbc
python@3
postgresql@16 or libpq
mysql-client, if MySQL plugin is included
```

Deliverable: a documented macOS dependency bootstrap script that installs build prerequisites and emits exact versions.

## Phase 3 - Client-first macOS arm64 build

### 3.1 Add client-only build switches if necessary

If the top-level build always descends into server/database plugin targets, introduce build options to reduce the first macOS target surface:

```cmake
option(IRODS_BUILD_SERVER "Build iRODS server components" ON)
option(IRODS_BUILD_CLIENTS "Build iRODS client libraries and iCommands" ON)
option(IRODS_BUILD_DATABASE_PLUGINS "Build iRODS database plugins" ON)
option(IRODS_BUILD_TESTS "Build test binaries" ON)
```

For the first macOS milestone, use:

```bash
cmake -S . -B build-macos-arm64 -GNinja \
  -DIRODS_USE_SYSTEM_DEPENDENCIES=ON \
  -DIRODS_BUILD_SERVER=OFF \
  -DIRODS_BUILD_DATABASE_PLUGINS=OFF \
  -DIRODS_BUILD_TESTS=ON \
  -DIRODS_USE_LIBSYSTEMD=OFF \
  -DCMAKE_PREFIX_PATH=/opt/homebrew
```

Then:

```bash
cmake --build build-macos-arm64 --target all-icommands
ctest --test-dir build-macos-arm64 --output-on-failure
```

Adjust target names after confirming the actual generated targets.

### 3.2 Audit source-level portability issues

Search and fix or gate:

- Linux-only headers: `sys/epoll.h`, `sys/inotify.h`, `linux/*`, `systemd/*`.
- Linux-only process/user assumptions: `/proc`, `setcap`, PAM paths, service user setup.
- Filesystem layout assumptions: `/etc/irods`, `/var/lib/irods`, `/var/log/irods`, `/usr/sbin`.
- Dynamic loader assumptions: `LD_LIBRARY_PATH`, ELF RUNPATH, `.so` suffixes.
- Platform macros: hardcoded `linux_platform` behavior.
- Warnings promoted to errors under Apple Clang.

Prefer small compatibility layers over scattering `#ifdef __APPLE__` throughout business logic.

### 3.3 Dynamic libraries and runtime paths on macOS

Add a macOS runpath/install-name policy:

- use CMake `INSTALL_RPATH` with `@loader_path` / `@rpath` for installed binaries;
- avoid Linux chrpath assumptions for macOS packaging;
- verify dynamic dependencies with `otool -L`;
- verify the packaged `iinit`, `ils`, `iput`, and `iget` run without manually setting `DYLD_LIBRARY_PATH`.

Deliverable: native macOS arm64 iCommands can connect to an existing Linux iRODS zone and perform basic operations.

## Phase 4 - macOS packaging

### 4.1 Homebrew formula first

Create a formula in a separate tap or in `packaging/homebrew/` that:

- builds from the fork branch or release tarball;
- installs iCommands, client libraries, headers, and config templates;
- depends on Homebrew packages listed in Phase 2;
- sets paths appropriate for Homebrew, not Linux FHS;
- includes a `test do` block that runs `iinit --help` or a non-network command first.

### 4.2 Optional CPack TGZ

Use a CPack TGZ artifact as a lower-level build artifact, not as the primary macOS distribution mechanism. It is useful for CI and debugging but less idiomatic for users.

Deliverable: `brew install` from the tap produces working arm64 iCommands on Apple Silicon.

## Phase 5 - CI and test environment

### 5.1 CI jobs

Add CI that covers:

1. Linux x86_64 existing behavior to avoid regressions.
2. Linux arm64 configure/build, preferably with native arm64 runners or QEMU only for smoke builds.
3. macOS arm64 configure/build.
4. macOS arm64 iCommands integration test against a Linux iRODS server container or remote test zone.

### 5.2 Test levels

Use three levels of tests:

- Configure tests: CMake configure reaches generation on every target platform.
- Build tests: client library and iCommands compile and link.
- Runtime smoke tests:
  - `iinit --help`
  - `ienv` with a generated environment
  - `ils` against a test server
  - `iput` / `iget` / checksum round trip

### 5.3 Server for integration tests

For macOS client tests, do not require a macOS server. Start a Linux iRODS server in CI or use a controlled test zone. The milestone is cross-platform client compatibility first.

Deliverable: every PR that touches platform/build code runs at least configure and client build checks for macOS arm64.

## Phase 6 - Linux arm64 full-server support

Once macOS client support is moving, add Linux arm64 support:

1. Build arm64 iRODS externals packages for Ubuntu arm64.
2. Verify `distro_distill.py` and CPack produce correct architecture strings (`arm64` for DEB, `aarch64` for RPM-style contexts).
3. Build full server and database plugin packages on native arm64.
4. Run install and post-install tests on Ubuntu arm64.
5. Publish packages in a clearly marked experimental channel.

Deliverable: Ubuntu arm64 DEB packages for server, runtime, iCommands, dev, and PostgreSQL database plugin.

## Phase 7 - Experimental macOS server support

Only start this after client support is stable.

Key decisions:

- Use launchd instead of systemd.
- Decide whether server state lives under Homebrew prefix, `/usr/local/var`, `/opt/homebrew/var`, or a user-configured directory.
- Document whether a local PostgreSQL server is supported on macOS or whether only remote catalog databases are supported.
- Audit authentication and account-management behavior on macOS.
- Decide which storage/resource plugins are meaningful on macOS.

Deliverable: explicit go/no-go decision for macOS server support, backed by a technical spike.

## Suggested first implementation PRs

1. `docs: add arm64 macOS port plan`
   - This file.
2. `cmake: introduce portable iRODS platform detection`
   - Adds normalized platform variables and keeps Linux behavior unchanged.
3. `cmake: gate Linux linker flags`
   - Prevents Darwin configure/link failures from GNU ld flags.
4. `cmake: allow CPack TGZ on Darwin`
   - Stops Linux distro detection from blocking macOS configure.
5. `cmake: add system dependency mode for macOS`
   - Allows Homebrew/system packages instead of `/opt/irods-externals`.
6. `build: add client-only macOS arm64 build path`
   - Adds build switches or target gating needed to compile iCommands first.
7. `ci: add macOS arm64 configure and client build job`
   - Makes regressions visible.
8. `packaging: add Homebrew formula for iCommands`
   - Gives users an installable artifact.

## Definition of done for first milestone

The first milestone is complete when all of these are true on Apple Silicon macOS:

- `cmake -S . -B build -GNinja ...` configures without Linux-only platform failures.
- iCommands and required client libraries compile natively as arm64 binaries.
- `file` reports arm64 Mach-O binaries for installed commands.
- `otool -L` shows sane Homebrew or packaged library references.
- `iinit`, `ils`, `iput`, and `iget` work against a Linux iRODS server.
- A Homebrew formula or documented install script installs the tools reproducibly.
- CI runs at least configure + client build for macOS arm64.
- Linux x86_64 build/package behavior remains unchanged.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| iRODS externals are Linux-package centric | Blocks reproducible macOS build | Use Homebrew dependencies first; port `irods/externals` only if necessary |
| Top-level build assumes server/database plugins | Inflates port scope | Add client-only/server-only build switches |
| Apple Clang warnings fail under `-Werror` | Build instability | Keep warning checks feature-probed; allow `IRODS_BUILD_WITH_WERROR=OFF` for port bring-up |
| ELF runpath assumptions do not translate to Mach-O | Runtime failures | Add explicit Darwin RPATH/install-name handling and verify with `otool -L` |
| CI lacks macOS arm64 runner availability | Regressions missed | Use self-hosted Apple Silicon runner if GitHub-hosted runner is unavailable |
| Full macOS server support pulls in launchd/PAM/filesystem decisions | Scope explosion | Make client-only support the first official target |

## Open questions

1. Should the fork aim for upstreamable incremental changes, or prioritize a working downstream macOS distribution first?
2. Is iCommands-only enough for the first release, or must the C++ client library/development headers be packaged too?
3. Should dependency reproducibility rely on Homebrew lockfiles/taps, or should `irods/externals` be extended for macOS arm64?
4. Which macOS versions must be supported?
5. Should Linux arm64 support be developed before or after Homebrew packaging?
6. What test zone should be used for automated macOS client integration tests?
