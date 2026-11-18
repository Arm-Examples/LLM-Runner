---
name: llm-build-and-ctest
description: Build and test the LLM wrapper on the host or Android, check JNI registration, or run the Rebar ML C++ graph tests.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Build and test

## Native wrapper and JNI

Use the native configure, build, and CTest commands in [AGENTS.md](../../AGENTS.md#validation). Set `-DLLM_FRAMEWORK` to one of the values in [configuration-options.cmake](../../scripts/cmake/configuration-options.cmake). Check `CMakeCache.txt` before reusing a build tree because backend and model test selections are cached.

For JNI coverage, configure with `-DBUILD_JNI_LIB=ON` and a JDK. List the tests with `ctest --test-dir build -N`, then run `ctest --test-dir build -R llm-jni-ctest --no-tests=error --output-on-failure`.

The [build diagnostics script](../../scripts/dev/llm_diagnostics.py) checks only for the Linux JNI library, `libllm-jni.so`. On macOS, use the JNI test above to verify `libllm-jni.dylib` if the script reports it missing.

## Android wrapper

Use a separate build tree and point `NDK_PATH` at the installed NDK:

```sh
cmake --preset=x-android-aarch64 -B build-android -DNDK_PATH="$NDK_PATH"
cmake --build build-android --parallel
```

When the task requires device validation, deploy the executable, matching shared libraries and model assets to the target and record the device result. If cross-platform configuration fails, run `python3 scripts/dev/llm_diagnostics.py --build-dir build-android` to inspect the cached build settings.

## Rebar ML core

In checkouts containing `rebar_ml/`, run the graph runtime tests from the repository root. Disabling the wrapper skips inference backends. Disabling model downloads still allows configure to provision shared test resources.

```sh
cmake --preset=native -B build-rebar -DBUILD_LLM_WRAPPER=OFF -DBUILD_REBAR=ON -DBUILD_LLM_TESTING=ON -DDOWNLOAD_LLM_MODELS=OFF
cmake --build build-rebar --target rebar_ml_core_cpp_tests --parallel
ctest --test-dir build-rebar -R '^rebar_ml_core_cpp_ctest$' --no-tests=error --output-on-failure
```
