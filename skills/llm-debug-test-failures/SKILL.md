---
name: llm-debug-test-failures
description: Diagnose LLM inference test failures or Rebar ML graph failures involving tee outputs, session completion, or queue overflow.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Diagnose an inference or graph test

## LLM inference tests

Rerun the failed cases from the same build and capture the model response. The C++ tests accept an absolute transcript path:

```sh
LLM_TEST_DEBUG_RESPONSES=1 LLM_TEST_TRANSCRIPT_PATH="$PWD/llm-test-transcript.txt" ctest --test-dir build --rerun-failed -V
```

For a failure reported by CI, use its registered test name to select the local case: `ctest --test-dir build -R '^<test-name>$' --no-tests=error -V`.

For JNI, use the Java invocation printed by verbose CTest and pass `-Dllm.tests.debug=true` before the main class. Compare the failing config, model root, rendered prompt, and context size with a passing case for that backend.

Compare the failing invocation with the [model layout for the selected backend](../../README.md#supported-models). Trace the first divergence through `src/cpp/frameworks/` into the fetched source for the revision in the build. If only the wording changed, verify the answer still satisfies the original assertion’s intent. Any revised assertion should still reject a plausible wrong answer.

## Rebar ML graph tests

For missing or duplicated tee output, follow `rebar_ml/test/cpp/RebarTest.cpp`: send a text item, finish inputs, then check each output for the item followed by end-of-stream. For backpressure or lost items, run the connection-policy cases directly:

```sh
./build-rebar/bin/rebar_ml_core_cpp_tests '[connection_options]'
```

Compare the result with the configured queue capacity and overflow policy in `rebar_ml/test/cpp/RebarConnectionOptionsTest.cpp`. The fail-on-overflow case observes `queue_full` at `finish_inputs()`.
