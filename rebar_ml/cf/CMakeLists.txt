#
# SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
#
# SPDX-License-Identifier: Apache-2.0
#

option(
    COMPUTE_FLOW_AUTO_PROVISION
    "Provision a Compute Flow Application SDK during CMake configure (runs Brick Manager via uv; may download resources)"
    ON
)

get_filename_component(_rebar_repo_root "${CMAKE_CURRENT_LIST_DIR}/../.." REALPATH)

set(_default_cf_target "native")
if(ANDROID OR DEFINED ANDROID_ABI)
    set(_default_cf_target "android_arm64")
elseif(DEFINED TARGET_PLATFORM AND TARGET_PLATFORM STREQUAL "linux-aarch64")
    # Cross compiling to linux-aarch64 requires a linux_arm64 Compute Flow SDK. Using a native SDK
    # (built for the host CPU, typically x86_64) will fail to link with "file in wrong format".
    set(_default_cf_target "linux_arm64")
elseif(CMAKE_CROSSCOMPILING
    AND CMAKE_SYSTEM_NAME STREQUAL "Linux"
    AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
    set(_default_cf_target "linux_arm64")
endif()
set(
    COMPUTE_FLOW_TARGET
    "${_default_cf_target}"
    CACHE STRING
    "Compute Flow build target used for provisioning: native|android_arm64|linux_arm64"
)
set_property(CACHE COMPUTE_FLOW_TARGET PROPERTY STRINGS native android_arm64 linux_arm64)

set(
    COMPUTE_FLOW_ARTIFACTS_DIR
    "${CMAKE_BINARY_DIR}/compute_flow"
    CACHE PATH
    "Directory used for Compute Flow artifacts (managed checkout, cf-home/, and provisioning lock)."
)

set(
    COMPUTE_FLOW_SDK_DIR
    ""
    CACHE PATH
    "Path to a Compute Flow Application SDK directory (the 'sdk/' output of 'compute-flow build <target>')"
)

set(_default_cf_src_dir "")
set(
    COMPUTE_FLOW_SRC_DIR
    "${_default_cf_src_dir}"
    CACHE PATH
    "Optional path to a local compute-flow repo. If empty, auto-provision clones a managed checkout under COMPUTE_FLOW_ARTIFACTS_DIR."
)

set(
    COMPUTE_FLOW_REPO_URL
    "https://github.com/ARM-software/compute-flow.git"
    CACHE STRING
    "Compute Flow git URL used when auto-provisioning needs to clone a checkout."
)

set(
    COMPUTE_FLOW_HOME_DIR
    ""
    CACHE PATH
    "Optional COMPUTE_FLOW_HOME directory. If empty, provisioning uses <COMPUTE_FLOW_ARTIFACTS_DIR>/cf-home."
)

set(
    COMPUTE_FLOW_ANDROID_NDK
    ""
    CACHE PATH
    "Android NDK root for Compute Flow provisioning (required for COMPUTE_FLOW_TARGET=android_arm64 if ANDROID_NDK/NDK_PATH are not set)"
)

set(
    COMPUTE_FLOW_LOCK_TIMEOUT
    "600"
    CACHE STRING
    "Timeout in seconds for lock to serialize concurrent Compute Flow provisioning."
)

set(
    COMPUTE_FLOW_CMAKE_EXECUTABLE
    ""
    CACHE STRING
    "Optional CMake executable used by Compute Flow provisioning (absolute path or a name on PATH; passed as COMPUTE_FLOW_CMAKE_EXECUTABLE)."
)

function(_rebar_provision_compute_flow_sdk)
    include("${_rebar_repo_root}/scripts/cmake/python-deps.cmake")
    llm_find_python_interpreter()

    if(COMPUTE_FLOW_ARTIFACTS_DIR STREQUAL "")
        message(FATAL_ERROR "USE_CF=ON requires COMPUTE_FLOW_ARTIFACTS_DIR to be set.")
    endif()

    set(_cf_src_dir "${COMPUTE_FLOW_SRC_DIR}")
    if(_cf_src_dir STREQUAL "")
        # Managed checkout path derived from the repo URL. The provisioning script pins the
        # Compute Flow revision it checks out.
        set(_cf_src_key "${COMPUTE_FLOW_REPO_URL}")
        string(MD5 _cf_src_hash "${_cf_src_key}")
        set(_cf_src_dir "${COMPUTE_FLOW_ARTIFACTS_DIR}/cf-src/${_cf_src_hash}")
        set(_cf_managed_checkout TRUE)
    endif()

    if(EXISTS "${_cf_src_dir}" AND NOT EXISTS "${_cf_src_dir}/pyproject.toml")
        message(FATAL_ERROR
            "COMPUTE_FLOW_SRC_DIR does not look like a compute-flow repo (missing pyproject.toml): "
            "${_cf_src_dir}"
        )
    endif()

    set(_cf_script "${_rebar_repo_root}/scripts/dev/provision_compute_flow.py")
    if(NOT EXISTS "${_cf_script}")
        message(FATAL_ERROR "Compute Flow provisioning script not found: ${_cf_script}")
    endif()

    file(MAKE_DIRECTORY "${COMPUTE_FLOW_ARTIFACTS_DIR}")

    if(COMPUTE_FLOW_HOME_DIR STREQUAL "")
        set(_cf_home_dir "${COMPUTE_FLOW_ARTIFACTS_DIR}/cf-home")
    else()
        set(_cf_home_dir "${COMPUTE_FLOW_HOME_DIR}")
    endif()

    set(_cf_sdk_path_file "${CMAKE_BINARY_DIR}/compute_flow_sdk_path.txt")
    set(_cf_cmd
        "${Python3_EXECUTABLE}"
        "${_cf_script}"
        "--cf-src-dir" "${_cf_src_dir}"
        "--cf-repo-url" "${COMPUTE_FLOW_REPO_URL}"
        "--cf-home" "${_cf_home_dir}"
        "--target" "${COMPUTE_FLOW_TARGET}"
        "--skip-if-ready"
        "--write-sdk-path" "${_cf_sdk_path_file}"
    )
    if(_cf_managed_checkout)
        list(APPEND _cf_cmd "--managed-checkout")
    endif()

    if(COMPUTE_FLOW_TARGET STREQUAL "android_arm64")
        set(_cf_ndk "")
        if(NOT COMPUTE_FLOW_ANDROID_NDK STREQUAL "")
            set(_cf_ndk "${COMPUTE_FLOW_ANDROID_NDK}")
        elseif(DEFINED ANDROID_NDK AND NOT ANDROID_NDK STREQUAL "")
            set(_cf_ndk "${ANDROID_NDK}")
        elseif(DEFINED ENV{ANDROID_NDK} AND NOT "$ENV{ANDROID_NDK}" STREQUAL "")
            set(_cf_ndk "$ENV{ANDROID_NDK}")
        elseif(DEFINED ENV{NDK_PATH} AND NOT "$ENV{NDK_PATH}" STREQUAL "")
            set(_cf_ndk "$ENV{NDK_PATH}")
        endif()

        if(_cf_ndk STREQUAL "")
            message(FATAL_ERROR
                "COMPUTE_FLOW_TARGET=android_arm64 requires an Android NDK path.\n"
                "Set -DCOMPUTE_FLOW_ANDROID_NDK=... or ANDROID_NDK/NDK_PATH env vars."
            )
        endif()
        list(APPEND _cf_cmd "--android-ndk" "${_cf_ndk}")
    endif()

    set(_cf_env_cmd ${_cf_cmd})
    if(NOT COMPUTE_FLOW_CMAKE_EXECUTABLE STREQUAL "")
        set(_cf_env_cmd
            "${CMAKE_COMMAND}"
            -E env
            "COMPUTE_FLOW_CMAKE_EXECUTABLE=${COMPUTE_FLOW_CMAKE_EXECUTABLE}"
            ${_cf_cmd}
        )
    endif()

    message(STATUS "Compute Flow: provisioning SDK (this may take a while on first configure)")
    message(STATUS "Compute Flow: artifacts dir: ${COMPUTE_FLOW_ARTIFACTS_DIR}")
    message(STATUS "Compute Flow: src dir: ${_cf_src_dir}")
    message(STATUS "Compute Flow: repo url: ${COMPUTE_FLOW_REPO_URL}")
    message(STATUS "Compute Flow: target: ${COMPUTE_FLOW_TARGET}")

    message(STATUS
        "Waiting to lock resource ${COMPUTE_FLOW_ARTIFACTS_DIR} "
        "Timeout: ${COMPUTE_FLOW_LOCK_TIMEOUT} seconds."
    )
    file(
        LOCK "${COMPUTE_FLOW_ARTIFACTS_DIR}"
        DIRECTORY
        GUARD PROCESS
        RESULT_VARIABLE _cf_lock_rc
        TIMEOUT "${COMPUTE_FLOW_LOCK_TIMEOUT}"
    )
    if(NOT _cf_lock_rc STREQUAL "0")
        message(FATAL_ERROR "Failed to acquire lock for dir ${COMPUTE_FLOW_ARTIFACTS_DIR}")
    endif()

    execute_process(
        COMMAND ${_cf_env_cmd}
        COMMAND_ECHO STDOUT
        RESULT_VARIABLE _cf_provision_rc
    )

    message(STATUS "Releasing locked resource ${COMPUTE_FLOW_ARTIFACTS_DIR}")
    file(LOCK "${COMPUTE_FLOW_ARTIFACTS_DIR}" DIRECTORY RELEASE)

    if(NOT _cf_provision_rc EQUAL 0)
        set(_cf_manual_cmd
            "${Python3_EXECUTABLE} ${_cf_script} --cf-src-dir ${_cf_src_dir} --cf-repo-url ${COMPUTE_FLOW_REPO_URL}"
        )
        string(APPEND _cf_manual_cmd " --cf-home ${_cf_home_dir} --target ${COMPUTE_FLOW_TARGET}")
        message(FATAL_ERROR
            "Compute Flow provisioning failed with exit code ${_cf_provision_rc}.\n"
            "Try running the script manually to see full output:\n"
            "  ${_cf_manual_cmd}"
        )
    endif()

    if(NOT EXISTS "${_cf_sdk_path_file}")
        message(FATAL_ERROR "Compute Flow provisioning did not produce expected file: ${_cf_sdk_path_file}")
    endif()
    file(READ "${_cf_sdk_path_file}" _cf_sdk_dir_raw)
    string(STRIP "${_cf_sdk_dir_raw}" _cf_sdk_dir)
    if(_cf_sdk_dir STREQUAL "")
        message(FATAL_ERROR "Compute Flow provisioning wrote an empty SDK path: ${_cf_sdk_path_file}")
    endif()

    set(COMPUTE_FLOW_SDK_DIR "${_cf_sdk_dir}" PARENT_SCOPE)
endfunction()

if(COMPUTE_FLOW_SDK_DIR STREQUAL "" AND DEFINED ENV{COMPUTE_FLOW_SDK_DIR} AND NOT "$ENV{COMPUTE_FLOW_SDK_DIR}" STREQUAL "")
    set(COMPUTE_FLOW_SDK_DIR "$ENV{COMPUTE_FLOW_SDK_DIR}")
endif()

if(COMPUTE_FLOW_SDK_DIR STREQUAL "")
    if(COMPUTE_FLOW_AUTO_PROVISION)
        _rebar_provision_compute_flow_sdk()
    else()
        message(FATAL_ERROR
            "USE_CF=ON requires COMPUTE_FLOW_SDK_DIR to be set (prebuilt SDK), or enable auto-provisioning:\n"
            "  -DCOMPUTE_FLOW_AUTO_PROVISION=ON\n"
            "Optional provisioning overrides:\n"
            "  -DCOMPUTE_FLOW_SRC_DIR=/path/to/compute-flow    (use an existing checkout)\n"
            "  -DCOMPUTE_FLOW_REPO_URL=...  (managed checkout source)\n"
            "  -DCOMPUTE_FLOW_CMAKE_EXECUTABLE=/path/to/cmake  (use an existing CMake install)\n"
        )
    endif()
endif()

if(NOT EXISTS "${COMPUTE_FLOW_SDK_DIR}/CMakeLists.txt")
    message(FATAL_ERROR
        "COMPUTE_FLOW_SDK_DIR does not look like a Compute Flow SDK directory (missing CMakeLists.txt): "
        "${COMPUTE_FLOW_SDK_DIR}"
    )
endif()

if(NOT TARGET compute_flow::sdk)
    add_subdirectory("${COMPUTE_FLOW_SDK_DIR}" compute_flow_sdk)
endif()

add_library(rebar_ml_compute_flow INTERFACE)
target_include_directories(rebar_ml_compute_flow INTERFACE
    "${CMAKE_CURRENT_LIST_DIR}/include")
target_link_libraries(rebar_ml_compute_flow INTERFACE compute_flow::sdk)
