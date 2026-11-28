# Copyright (c) 2026 Athena Decision Systems SAS.
#
# The toolchain that turns our Python players into Hearts Bot Arena programs (wasm32-wasip1): CPython built for WASI
# with its own Tools/wasm script, the WASI SDK it names, wasmtime (which that script runs python.wasm with) and
# binaryen's wasm-opt.  It builds CPython once; arena/build.py does the rest against it.  Built for the machine it runs
# on (arm64 or x86-64): the output, WebAssembly, is the same on both.
FROM debian:12

ARG PYTHON=3.14.10
ARG WASI_SDK=24
ARG WASMTIME=51.0.0
ARG BINARYEN=133

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential git python3 ca-certificates curl pkg-config xz-utils zlib1g-dev libffi-dev libssl-dev \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; arch="$(uname -m)"; \
    case "$arch" in aarch64) sdk=arm64; wt=aarch64; bn=aarch64 ;; x86_64) sdk=x86_64; wt=x86_64; bn=x86_64 ;; esac; \
    curl -sSfL "https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-${WASI_SDK}/wasi-sdk-${WASI_SDK}.0-${sdk}-linux.tar.gz" \
        | tar xz -C /opt; \
    ln -s /opt/wasi-sdk-${WASI_SDK}.0-${sdk}-linux /opt/wasi-sdk; \
    curl -sSfL "https://github.com/bytecodealliance/wasmtime/releases/download/v${WASMTIME}/wasmtime-v${WASMTIME}-${wt}-linux.tar.xz" \
        | tar xJ -C /opt; \
    ln -s /opt/wasmtime-v${WASMTIME}-${wt}-linux/wasmtime /usr/local/bin/wasmtime; \
    curl -sSfL "https://github.com/WebAssembly/binaryen/releases/download/version_${BINARYEN}/binaryen-version_${BINARYEN}-${bn}-linux.tar.gz" \
        | tar xz -C /opt; \
    ln -s /opt/binaryen-version_${BINARYEN}/bin/wasm-opt /usr/local/bin/wasm-opt

ENV WASI_SDK_PATH=/opt/wasi-sdk

# CPython: a native build Python, then the WASI one.  The native one also serves build.py, so that the bytecode it
# freezes is of the same version as the interpreter that runs it.
RUN set -eux; \
    curl -sSfL "https://www.python.org/ftp/python/${PYTHON}/Python-${PYTHON}.tar.xz" | tar xJ -C /opt; \
    ln -s /opt/Python-${PYTHON} /opt/cpython; \
    cd /opt/cpython; \
    python3 Tools/wasm/wasi configure-build-python -- -q; \
    python3 Tools/wasm/wasi make-build-python; \
    python3 Tools/wasm/wasi configure-host -- -q; \
    python3 Tools/wasm/wasi make-host

ENV BUILD_PYTHON=/opt/cpython/cross-build/build/python
WORKDIR /work
