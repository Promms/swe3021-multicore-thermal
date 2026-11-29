#!/usr/bin/env bash
set -euo pipefail
if [[ $(id -u) -ne 0 ]]; then
    echo "Run with sudo, or through WSL as root." >&2
    exit 1
fi
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential git ca-certificates curl aria2 scons python3-dev python3-venv \
    zlib1g-dev m4 pkg-config libprotobuf-dev protobuf-compiler libprotoc-dev \
    libgoogle-perftools-dev libboost-all-dev libhdf5-dev libpng-dev \
    libelf-dev libcapstone-dev lld

