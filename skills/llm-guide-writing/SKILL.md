---
name: llm-guide-writing
description: Write or revise user-facing LLM Runner build guides, integration examples, or backend and CLI reference pages.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Write a guide or worked example

Start with the reader’s task and choose its home in the [documentation index](../../docs/README.md). For documentation requests, use the [integration guide](../../docs/integration.md) for worked applications, the [README](../../README.md) for backend layouts and CLI options, and the [build guide](../../docs/build_and_config_guide.md) for platform instructions. Link to the page that owns a flag or model layout when another guide needs it.

State the working directory, backend, preset and assets needed for the example. Take flag names from the owning CMake file or CLI parser and model paths from `scripts/py/requirements.json` and `model_configuration_files/`. Keep commands in execution order and define variables before their first use.

Validate the example as printed. For a C++ walkthrough, build the displayed source and run the displayed invocation. For a benchmark, check the requested output file or metrics. Record the platform exercised and any substitutions such as cached model assets.

Link new pages from the documentation index. If a page has a table of contents, update it when you add, rename, move or remove a heading. Verify relative links and heading anchors.
