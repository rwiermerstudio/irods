#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This bootstrap script is intended for macOS/Homebrew hosts." >&2
  exit 1
fi

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required. Install it from https://brew.sh/ and re-run this script." >&2
  exit 1
fi

packages=(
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
  jsoncons
  python@3
  libpq
)

brew update
brew install "${packages[@]}"

brew_prefix="$(brew --prefix)"
cat <<EOF

Homebrew dependency bootstrap complete.

Suggested iRODS client-build configure flags:
  -DIRODS_USE_SYSTEM_DEPENDENCIES=ON
  -DIRODS_USE_LIBSYSTEMD=OFF
  -DCMAKE_PREFIX_PATH=${brew_prefix}

Installed dependency versions:
EOF
brew list --versions "${packages[@]}"
