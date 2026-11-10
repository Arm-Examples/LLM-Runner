//
// SPDX-FileCopyrightText: Copyright 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
//
// SPDX-License-Identifier: Apache-2.0
//

#pragma once

#include "rebar/core.hpp"

namespace compute_flow {
class TensorDict;
}  // namespace compute_flow

namespace rebar_ml {

template <>
constexpr TypeId type_id_of<compute_flow::TensorDict>() {
    return TypeId::tensor_dict;
}

}  // namespace rebar_ml
