# SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
#
# SPDX-License-Identifier: Apache-2.0
#

# Toolchain file used by scripts/dev/provision_compute_flow.py to seed cache defaults for
# Compute Flow builds. It intentionally does not set compilers or target system.

# google/benchmark (used by some nested dependencies, e.g. XNNPACK benchmarks) enables its own unit
# tests by default, which requires a bundled or downloaded GoogleTest checkout. Disable benchmark's
# internal tests for provisioning builds to avoid needing googletest sources.
set(BENCHMARK_ENABLE_TESTING OFF CACHE BOOL "Disable google/benchmark unit tests for provisioning builds")
set(BENCHMARK_ENABLE_GTEST_TESTS OFF CACHE BOOL "Disable google/benchmark GoogleTest-based tests for provisioning builds")
set(BENCHMARK_USE_BUNDLED_GTEST OFF CACHE BOOL "Do not require bundled googletest for provisioning builds")

