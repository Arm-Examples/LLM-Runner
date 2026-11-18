---
name: llm-benchmark-workflow
description: Measure or compare prefill, decode and time to first token with llm-bench-cli.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Measure inference performance

## Run a baseline

Build the target backend with `-DBUILD_BENCHMARK=ON`. For text benchmarks, pass the backend’s model file (GGUF for llama.cpp, PTE for ExecuTorch) or package directory (MNN) to `-m`. When `--scenario` includes an image, pass a wrapper config JSON with `model.isVision=true` to `-m`.

For example, run the installed llama.cpp model from the repository root:

```sh
MODEL_PATH=resources_downloaded/models/llama.cpp/llama-3.2-1b/Llama-3.2-1B-Instruct-Q4_0.gguf
./build/bin/llm-bench-cli -m "$MODEL_PATH" -i 128 -o 64 -c 2048 -t 4 -n 3 -w 1
```

## Compare results

For comparisons, hold the model, device, token counts, threads, warmups and measured iterations constant. Report backend revisions, build flags and baseline versus candidate values for prefill and decode separately. Capture TTFT when investigating first-token latency. On Android, deploy matching backend libraries and the OpenMP runtime if the build uses it. See the [benchmark guide](../../docs/benchmarking.md) for profiling commands and the [CLI reference](../../README.md#llm-benchmark) for scenario fields and output units.
