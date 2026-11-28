#!/bin/sh
# Copyright (c) 2026 Athena Decision Systems SAS.
# Build one of our players as an arena program, arena/out/<kind>.wasm: arena/build.sh expert [--name NAME].
# The first run builds the toolchain image from arena/Dockerfile.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
docker image inspect hearts-arena-build >/dev/null 2>&1 || docker build -t hearts-arena-build "$here"
exec docker run --rm -v "$repo:/work" -w /work hearts-arena-build \
    sh -c 'exec /opt/cpython/cross-build/*-linux-gnu/python arena/build.py "$@"' build "$@"
