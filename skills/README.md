<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Repository skills

Choose a workflow below or include its file path in your request, such as `skills/llm-build-and-ctest/SKILL.md`.

| Workflow | Use it to |
| --- | --- |
| [Build and test](llm-build-and-ctest/SKILL.md) | Build the LLM wrapper, check JNI coverage, or run the Rebar ML core CTest. |
| [Add a model or change its configuration](llm-add-model-support/SKILL.md) | Wire model assets, configuration JSON and backend-specific tests, or change a shared model configuration key. |
| [Diagnose an inference or graph test](llm-debug-test-failures/SKILL.md) | Trace incorrect model output or diagnose Rebar ML port delivery, session completion, and queue overflow. |
| [Measure inference performance](llm-benchmark-workflow/SKILL.md) | Measure or compare prefill, decode and time to first token with llm-bench-cli. |
| [Update Java/JNI bindings](llm-binding-updates/SKILL.md) | Change a Java-visible LLM operation and keep its JNI entry point, C++ behavior and caller-facing tests aligned. |
| [Write a guide or worked example](llm-guide-writing/SKILL.md) | Write or revise user-facing LLM Runner build guides, integration examples, or backend and CLI reference pages. |
| [Keep skills current](llm-maintain-skills/SKILL.md) | Check a local change, merged commit or branch for outdated skill instructions. |

When code changes a documented step or expected result, use [Keep skills current](llm-maintain-skills/SKILL.md) to update the affected instructions in the same change.

Each workflow lives in `skills/<skill-name>/SKILL.md`. Use existing commands from CMake, CTest and `scripts/dev/`. Put shared repository conventions in [AGENTS.md](../AGENTS.md) and user-facing instructions in the [documentation](../docs/README.md).
