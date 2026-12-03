---
name: llm-maintain-skills
description: Check repository skills against a working change, commit, or branch diff and update instructions when a documented workflow changes.
---

<!--
    SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>

    SPDX-License-Identifier: Apache-2.0
-->

# Keep skills current

1. Identify the change under review. For local work, use `git diff HEAD` for tracked edits and `git status --short` for new files. For a commit, use `git show <commit>`. For a branch, compare with its target using `git diff <base>...HEAD`.
2. Work out what someone following the old instructions would do differently. Look for changes to commands, defaults, prerequisites, asset layouts, API behavior or expected results. Use the [skill index](../README.md) to find workflows that rely on that behavior. Search both old and new names with `rg -n -F -- 'term' skills AGENTS.md docs` to catch stale examples and links.
3. Check each affected instruction against the implementation and its callers. For example, an image benchmark may change the required model input while leaving the CLI flag name intact. Check the parser and runtime validation before revising the benchmark skill. Keep edits scoped to the changed behavior. If the existing workflow still works as written, no skill edit is needed.
4. Verify the revised step with the smallest representative run. For a renamed CTest, list the tests in the relevant build and run the new name with `--no-tests=error`. For a documentation move, resolve the relative link from the skill directory. Report what you verified and any platform or asset limitation. For review-only requests, return findings in chat.
