---
name: llm-add-model-support
description: Wire model assets, configuration JSON and backend-specific tests, or change a shared model configuration key.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Add a model or change its configuration

## Choose a config and assets

Start with a working config for the same backend and modality in `model_configuration_files/`. Check the [backend model layouts](../../README.md#supported-models) against the loader. For example, ExecuTorch requires a compatible tokenizer alongside its exported program.

For downloaded assets, update the backend’s entries in `scripts/py/requirements.json` with the URL, destination and digest. Verify the local artifact with `cmake -E sha256sum FILE`. Keep model binaries out of Git.

## Validate the change

- For a new JSON key, update `src/cpp/config/` and exercise both the new value and a config that omits it in `test/cpp/LlmConfigTest.cpp`.
- For a new model, add its config to the matching `CONFIG_FILE_NAME` branch in `test/CMakeLists.txt`. Configure for that backend and use `ctest --test-dir build -N` to find the registered case. If the case is missing from an existing build, configure the same backend in a fresh build directory because CMake caches `CONFIG_FILE_NAME`. Build and run the case there and check an expected answer or image label before adding the model and license to the README’s supported-models table.
