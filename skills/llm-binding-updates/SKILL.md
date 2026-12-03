---
name: llm-binding-updates
description: Change a Java-visible LLM operation and keep its JNI entry point, C++ behavior and caller-facing tests aligned.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Update Java/JNI bindings

Trace the operation from the public method and private native declaration in `src/java/com/arm/Llm.java` through its `Java_com_arm_Llm_*` entry point in `src/cpp/LlmJni.cpp`. Follow the call to `src/cpp/interface/Llm.hpp` and its implementation when the native contract changes.

Match the Java argument order, JNI types and return value. Reuse the existing handle lookup and Java exception path for similar operations. Preserve the translation the Java caller observes. For example, `getNextTokenJNI` converts an absent native token or a stop text piece to `LLM::endToken`.

Exercise the changed operation through `test/java/com/arm/LlmTestJNI.java`. For a shared native behavior change, also exercise the corresponding C++ case. Use a JNI-enabled build and confirm the affected model’s JNI test ran. See [Build and test](../llm-build-and-ctest/SKILL.md).
