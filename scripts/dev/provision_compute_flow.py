#!/usr/bin/env python3
#
# SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
#
# SPDX-License-Identifier: Apache-2.0
#

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


DEFAULT_CF_REPO_URL = "https://github.com/ARM-software/compute-flow.git"
COMPUTE_FLOW_TAG = "e9d10e4c3b6ef624063eea10f25ba2793ad16d2b"
SDK_TOMBSTONE_FILENAME = ".rebar_ml_cf_sdk_tombstone.json"


@dataclass(frozen=True)
class InstalledModel:
    brick: str
    model: str
    package_dir: Path


def _run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    printable = " ".join(shlex.quote(part) for part in cmd)
    if cwd is not None:
        print(f"+ (cd {shlex.quote(str(cwd))} && {printable})")
    else:
        print(f"+ {printable}")
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        text=True,
        check=True,
        capture_output=capture_output,
    )


def _repo_root() -> Path:
    try:
        p = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
        if p.returncode == 0 and (p.stdout or "").strip():
            return Path(p.stdout.strip()).resolve()
    except FileNotFoundError:
        pass
    return Path(__file__).resolve().parents[2]


def _ensure_cf_checkout(dst: Path, *, repo_url: str, managed_checkout: bool = False) -> None:
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", repo_url, str(dst)])

    if not (dst / "pyproject.toml").is_file():
        raise RuntimeError(f"CF source dir exists but does not look like compute-flow: {dst}")

    commit_check = subprocess.run(
        ["git", "-C", str(dst), "cat-file", "-e", f"{COMPUTE_FLOW_TAG}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if commit_check.returncode != 0:
        _run(["git", "-C", str(dst), "fetch", "--all", "--tags", "--prune"])

    # A managed checkout may contain the patch from an earlier configure. Discard
    # tracked changes before applying the current patch, including when the pinned
    # revision has not changed. Leave user-provided checkouts untouched.
    checkout_cmd = ["git", "-C", str(dst), "checkout"]
    if managed_checkout:
        checkout_cmd.append("--force")
    _run([*checkout_cmd, COMPUTE_FLOW_TAG])


def _sdk_dir(cf_src_dir: Path, target: str) -> Path:
    build_dir = cf_src_dir / ("build_native" if target == "native" else f"build_{target}")
    return build_dir / "sdk"


def _sdk_tombstone_path(sdk_dir: Path) -> Path:
    return sdk_dir / SDK_TOMBSTONE_FILENAME


def _sdk_layout_looks_ready(sdk_dir: Path) -> bool:
    if not (sdk_dir / "CMakeLists.txt").is_file():
        return False
    lib_dir = sdk_dir / "lib"
    if not lib_dir.is_dir():
        return False
    # Basic sanity: the SDK CMakeLists expects libraries to exist under lib/.
    return any(path.is_file() for path in lib_dir.rglob("*"))


def _sdk_is_ready(sdk_dir: Path, expected_tombstone: dict) -> bool:
    return (
        _sdk_tombstone_path(sdk_dir).is_file()
        and _sdk_layout_looks_ready(sdk_dir)
        and _read_sdk_tombstone(sdk_dir) == expected_tombstone
    )


def _read_sdk_tombstone(sdk_dir: Path) -> dict:
    tombstone_path = _sdk_tombstone_path(sdk_dir)
    try:
        return json.loads(tombstone_path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001 - surfaces a clear error message to the user.
        raise RuntimeError(f"Failed to read SDK tombstone JSON: {tombstone_path}") from e


def _write_sdk_tombstone(sdk_dir: Path, payload: dict) -> None:
    sdk_dir.mkdir(parents=True, exist_ok=True)
    tombstone_path = _sdk_tombstone_path(sdk_dir)
    tmp_path = tombstone_path.with_name(tombstone_path.name + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(tombstone_path)


def _sdk_build_inputs(
    *, root: Path, cf_src_dir: Path, cf_home: Path, sdk_dir: Path,
    repo_url: str, target: str, android_ndk: Path | None, args: argparse.Namespace,
) -> dict:
    patch_file = root / "scripts/py/patches/compute-flow/0001-disable-llama-cpp-runner.patch"
    return {
        "schema_version": 2,
        "compute_flow": {
            "repo_url": repo_url,
            "tag": COMPUTE_FLOW_TAG,
            "target": target,
            "src_dir": str(cf_src_dir),
            "home": str(cf_home),
            "sdk_dir": str(sdk_dir),
            "android_ndk": str(android_ndk) if android_ndk is not None else None,
            "patch_sha256": hashlib.sha256(patch_file.read_bytes()).hexdigest(),
            "provision_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "build_options": {
                "from_source": args.from_source,
                "streamline": args.streamline,
                "install_all_bricks": args.install_all_bricks,
                "bricks": args.brick,
                "no_model_install": args.no_model_install,
                "models": args.model,
            },
        },
    }


def _is_git_repo(repo_dir: Path) -> bool:
    try:
        p = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        return p.returncode == 0 and (p.stdout or "").strip() == "true"
    except FileNotFoundError:
        return False


def _apply_git_patch(repo_dir: Path, patch_file: Path) -> None:
    if not patch_file.is_file():
        raise RuntimeError(f"Patch file does not exist: {patch_file}")
    if not _is_git_repo(repo_dir):
        raise RuntimeError(f"Repo dir is not a git work tree: {repo_dir}")

    # If the patch is already applied, `git apply --reverse --check` will succeed.
    reverse_check = subprocess.run(
        ["git", "-C", str(repo_dir), "apply", "--reverse", "--check", str(patch_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    if reverse_check.returncode == 0:
        print(f"Patch already applied: {patch_file}")
        return

    check = subprocess.run(
        ["git", "-C", str(repo_dir), "apply", "--check", str(patch_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        raise RuntimeError(
            "Patch does not apply cleanly:\n"
            f"  repo:  {repo_dir}\n"
            f"  patch: {patch_file}\n"
            f"  out:   {(check.stdout or '').strip()}\n"
            f"  err:   {(check.stderr or '').strip()}\n"
        )

    apply = subprocess.run(
        ["git", "-C", str(repo_dir), "apply", str(patch_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    if apply.returncode != 0:
        raise RuntimeError(
            "Failed to apply patch:\n"
            f"  repo:  {repo_dir}\n"
            f"  patch: {patch_file}\n"
            f"  out:   {(apply.stdout or '').strip()}\n"
            f"  err:   {(apply.stderr or '').strip()}\n"
        )
    print(f"Applied patch: {patch_file}")


def _apply_rebar_ml_patches(root: Path, cf_src_dir: Path) -> None:
    # rebar-ml carries local patches as `git apply` patches under scripts/py/patches/.
    patch_file = root / "scripts" / "py" / "patches" / "compute-flow" / "0001-disable-llama-cpp-runner.patch"
    _apply_git_patch(cf_src_dir, patch_file)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Provision a Compute Flow (CF) Application SDK for Rebar integration using the "
            "Compute Flow Brick Manager CLI."
        )
    )
    parser.add_argument(
        "--cf-src-dir",
        type=Path,
        default=None,
        help=(
            "Path to a compute-flow repo. If missing, defaults to '<repo_root>/cf/compute-flow'. "
            "If the path does not exist, the script clones it using --cf-repo-url."
        ),
    )
    parser.add_argument("--cf-repo-url", type=str, default=DEFAULT_CF_REPO_URL, help="Compute Flow git URL (for cloning).")
    parser.add_argument(
        "--managed-checkout",
        action="store_true",
        help="Treat --cf-src-dir as a managed clone; discard tracked edits before applying the current patch.",
    )
    parser.add_argument(
        "--cf-home",
        type=Path,
        default=None,
        help="COMPUTE_FLOW_HOME directory (registry cache, toolchains, installed models).",
    )
    parser.add_argument(
        "--target",
        type=str,
        default="android_arm64",
        choices=["native", "android_arm64", "linux_arm64"],
        help="Compute Flow build target (default: android_arm64).",
    )
    parser.add_argument(
        "--android-ndk",
        type=Path,
        default=None,
        help="Android NDK root (required for --target android_arm64). Defaults to ANDROID_NDK or NDK_PATH env vars.",
    )
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 4, help="Parallel build jobs (default: host CPU count).")

    parser.add_argument("--no-uv-sync", action="store_true", help="Skip 'uv sync'.")
    parser.add_argument("--no-update", action="store_true", help="Skip 'compute-flow update'.")

    brick_group = parser.add_mutually_exclusive_group()
    brick_group.add_argument("--install-all-bricks", action="store_true", help="Install all cached bricks (brick source only).")
    brick_group.add_argument(
        "--brick",
        action="append",
        default=[],
        help="Install one brick source (repeatable). Example: --brick stt:moonshine",
    )

    parser.add_argument("--no-model-install", action="store_true", help="Skip 'compute-flow model install ...'.")
    parser.add_argument(
        "--model",
        action="append",
        nargs=2,
        default=[],
        metavar=("BRICK", "MODEL"),
        help=(
            "Install one model package (repeatable). Example: --model stt:moonshine moonshine-base-en"
        ),
    )

    parser.add_argument("--from-source", action="store_true", help="Pass '--from-source' to 'compute-flow build'.")
    parser.add_argument("--streamline", action="store_true", help="Pass '--streamline' to 'compute-flow build'.")
    parser.add_argument("--no-build", action="store_true", help="Skip 'compute-flow build'.")
    parser.add_argument(
        "--skip-if-ready",
        action="store_true",
        help="Exit successfully without doing work if the expected SDK directory already exists.",
    )
    parser.add_argument(
        "--write-sdk-path",
        type=Path,
        default=None,
        help="Write the absolute SDK directory path to this file.",
    )
    parser.add_argument(
        "--write-json",
        type=Path,
        default=None,
        help="Write a JSON summary to this file (includes sdk_dir + model package paths).",
    )
    args = parser.parse_args()

    root = _repo_root()

    if args.cf_src_dir is None:
        cf_src_dir = root / "cf" / "compute-flow"
    else:
        cf_src_dir = args.cf_src_dir
    cf_src_dir = cf_src_dir.expanduser().resolve()

    if args.cf_home is None:
        cf_home = root / ".compute-flow"
    else:
        cf_home = args.cf_home
    cf_home = cf_home.expanduser().resolve()

    android_ndk = args.android_ndk
    if args.target == "android_arm64":
        if android_ndk is None:
            env_ndk = os.environ.get("ANDROID_NDK") or os.environ.get("NDK_PATH")
            android_ndk = Path(env_ndk).expanduser() if env_ndk else None
        if android_ndk is None:
            raise RuntimeError("--target android_arm64 requires --android-ndk (or ANDROID_NDK/NDK_PATH env var).")
        android_ndk = android_ndk.expanduser().resolve()
        if not android_ndk.is_dir():
            raise RuntimeError(f"Android NDK path does not exist: {android_ndk}")

    print("Compute Flow provisioning:")
    print(f"  repo root:      {root}")
    print(f"  cf src dir:     {cf_src_dir}")
    print(f"  cf home:        {cf_home}")
    print(f"  cf tag:         {COMPUTE_FLOW_TAG}")
    print(f"  target:         {args.target}")
    if android_ndk is not None:
        print(f"  android ndk:    {android_ndk}")
    print(f"  jobs:           {args.jobs}")

    _ensure_cf_checkout(cf_src_dir, repo_url=args.cf_repo_url, managed_checkout=args.managed_checkout)

    _apply_rebar_ml_patches(root, cf_src_dir)

    expected_sdk_dir = _sdk_dir(cf_src_dir, args.target)
    expected_tombstone = _sdk_build_inputs(
        root=root,
        cf_src_dir=cf_src_dir,
        cf_home=cf_home,
        sdk_dir=expected_sdk_dir.resolve(),
        repo_url=args.cf_repo_url,
        target=args.target,
        android_ndk=android_ndk,
        args=args,
    )
    tombstone_path = _sdk_tombstone_path(expected_sdk_dir)
    if expected_sdk_dir.exists() and not tombstone_path.is_file():
        build_dir = expected_sdk_dir.parent
        raise RuntimeError(
            "Compute Flow SDK dir exists but is missing the rebar-ml tombstone file.\n"
            "This usually means a previous provisioning run was interrupted, leaving a partial/dirty SDK.\n"
            f"  sdk_dir:    {expected_sdk_dir}\n"
            f"  expected:   {tombstone_path}\n"
            "Corrective action:\n"
            f"  - Delete the SDK build dir and re-configure/re-run provisioning: {build_dir}\n"
            f"    (e.g. rm -rf {build_dir})\n"
            "  - Or wipe your full build tree/artifacts dir (recommended for CI)."
        )

    if tombstone_path.is_file() and not _sdk_layout_looks_ready(expected_sdk_dir):
        build_dir = expected_sdk_dir.parent
        tombstone_preview = ""
        try:
            tombstone_preview = json.dumps(_read_sdk_tombstone(expected_sdk_dir), indent=2)
        except Exception:
            tombstone_preview = "<unreadable>"
        raise RuntimeError(
            "Compute Flow SDK tombstone is present, but the SDK layout does not look complete.\n"
            "This suggests a corrupted build dir.\n"
            f"  sdk_dir:    {expected_sdk_dir}\n"
            f"  tombstone:  {tombstone_path}\n"
            f"  tombstone contents:\n{tombstone_preview}\n"
            "Corrective action:\n"
            f"  - Delete the SDK build dir and re-configure/re-run provisioning: {build_dir}\n"
            f"    (e.g. rm -rf {build_dir})\n"
            "  - Or wipe your full build tree/artifacts dir (recommended for CI)."
        )

    if args.skip_if_ready and _sdk_is_ready(expected_sdk_dir, expected_tombstone):
        sdk_dir = expected_sdk_dir.resolve()
        print(f"Compute Flow SDK already present: {sdk_dir}")
        if args.write_sdk_path is not None:
            args.write_sdk_path.parent.mkdir(parents=True, exist_ok=True)
            args.write_sdk_path.write_text(str(sdk_dir) + "\n", encoding="utf-8")
        return 0

    if args.no_build and tombstone_path.is_file() and _read_sdk_tombstone(expected_sdk_dir) != expected_tombstone:
        raise RuntimeError(
            "Compute Flow SDK build inputs changed, but --no-build prevents refreshing the SDK: "
            f"{expected_sdk_dir}"
        )

    cf_home.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["COMPUTE_FLOW_HOME"] = str(cf_home)
    if android_ndk is not None:
        env["COMPUTE_FLOW_ANDROID_NDK_ROOT"] = str(android_ndk)
    # Ensure `uv` caches are written somewhere writable when running under a
    # workspace-limited sandbox (avoid the default `~/.cache/uv`).
    xdg_cache_home = cf_home / "xdg-cache"
    xdg_cache_home.mkdir(parents=True, exist_ok=True)
    env["XDG_CACHE_HOME"] = str(xdg_cache_home)

    try:
        _run(["uv", "--version"], capture_output=True, env=env)
    except FileNotFoundError as e:
        raise RuntimeError("uv is required but was not found on PATH.") from e

    if not args.no_uv_sync:
        _run(["uv", "sync", "--frozen"], cwd=cf_src_dir, env=env)

    if not args.no_update:
        _run(["uv", "run", "compute-flow", "update"], cwd=cf_src_dir, env=env)

    bricks: list[str] = list(args.brick)
    if not args.install_all_bricks and not bricks:
        bricks = ["stt:moonshine"]

    if args.install_all_bricks:
        _run(["uv", "run", "compute-flow", "brick", "install", "--all"], cwd=cf_src_dir, env=env)
    else:
        for brick in bricks:
            _run(["uv", "run", "compute-flow", "brick", "install", brick], cwd=cf_src_dir, env=env)

    models: list[tuple[str, str]] = list(args.model)
    if not args.no_model_install and not models and "stt:moonshine" in bricks:
        models = [("stt:moonshine", "moonshine-base-en")]

    installed_models: list[InstalledModel] = []
    if not args.no_model_install:
        for brick, model in models:
            _run(["uv", "run", "compute-flow", "model", "install", brick, model], cwd=cf_src_dir, env=env)
            p = _run(
                ["uv", "run", "compute-flow", "model", "path", brick, model],
                cwd=cf_src_dir,
                env=env,
                capture_output=True,
            )
            package_dir = Path((p.stdout or "").strip()).expanduser()
            if not package_dir.is_absolute():
                package_dir = (cf_src_dir / package_dir).resolve()
            else:
                package_dir = package_dir.resolve()
            installed_models.append(InstalledModel(brick=brick, model=model, package_dir=package_dir))

    if not args.no_build:
        # If we're about to rebuild the SDK, remove any existing tombstone so a failed build can't leave
        # a stale "ready" marker behind.
        if tombstone_path.is_file():
            tombstone_path.unlink()
        build_env = env.copy()
        if not build_env.get("CMAKE_POLICY_VERSION_MINIMUM"):
            # CMake 4 removed compatibility with policy versions earlier than 3.5. Setting this
            # variable allows third-party dependencies that still declare cmake_minimum_required
            # with older versions to configure under newer CMake toolchains.
            build_env["CMAKE_POLICY_VERSION_MINIMUM"] = "3.5"
        if not build_env.get("CMAKE_TOOLCHAIN_FILE"):
            provisioning_toolchain = (
                root
                / "scripts"
                / "cmake"
                / "toolchains"
                / "compute-flow-provisioning.cmake"
            )
            if provisioning_toolchain.is_file():
                build_env["CMAKE_TOOLCHAIN_FILE"] = str(provisioning_toolchain.resolve())

        build_cmd = ["uv", "run", "compute-flow", "build", args.target, "-j", str(args.jobs)]
        if args.from_source:
            build_cmd.append("--from-source")
        if args.streamline:
            build_cmd.append("--streamline")
        _run(build_cmd, cwd=cf_src_dir, env=build_env)

    sdk_dir = expected_sdk_dir.resolve()
    if not _sdk_layout_looks_ready(sdk_dir):
        raise RuntimeError(f"Compute Flow SDK did not appear at expected path: {sdk_dir}")
    _write_sdk_tombstone(sdk_dir, expected_tombstone)

    print("\nCompute Flow SDK ready:")
    print(f"  sdk: {sdk_dir}")
    print("Suggested CMake args:")
    print(f"  -DUSE_CF=ON -DCOMPUTE_FLOW_SDK_DIR={sdk_dir}")

    if installed_models:
        print("\nInstalled model packages:")
        for entry in installed_models:
            print(f"  {entry.brick} {entry.model}: {entry.package_dir}")

    if args.write_sdk_path is not None:
        args.write_sdk_path.parent.mkdir(parents=True, exist_ok=True)
        args.write_sdk_path.write_text(str(sdk_dir) + "\n", encoding="utf-8")

    if args.write_json is not None:
        args.write_json.parent.mkdir(parents=True, exist_ok=True)
        args.write_json.write_text(
            json.dumps(
                {
                    "compute_flow": {
                        "src_dir": str(cf_src_dir),
                        "home": str(cf_home),
                        "target": args.target,
                        "sdk_dir": str(sdk_dir),
                        "android_ndk": str(android_ndk) if android_ndk is not None else None,
                        "tag": COMPUTE_FLOW_TAG,
                        "installed_models": [
                            {
                                "brick": m.brick,
                                "model": m.model,
                                "package_dir": str(m.package_dir),
                            }
                            for m in installed_models
                        ],
                    },
                    "rebar": {
                        "cmake_args": [
                            "-DUSE_CF=ON",
                            f"-DCOMPUTE_FLOW_SDK_DIR={sdk_dir}",
                        ]
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return_code = 2 if isinstance(e, RuntimeError) else 1
        raise SystemExit(return_code)
