#pragma once

namespace RMath {
// Preserve the legacy expression's integer promotions and its zero/NaN
// sign handling. As with unary minus, the signed minimum of the promoted
// type is outside the domain; callers needing that magnitude must widen.
template<class T>
constexpr auto absolute(T value) -> decltype(value > 0 ? value : -value) {
    return value > 0 ? value : -value;
}

// Compare in the original operand types, then return the conditional
// expression's common value type (not necessarily the input's type).
// This deliberately retains mixed-type conversions and lower-first ordering.
template<class T, class L, class H>
constexpr auto clamp(T value, L lower, H upper)
    -> decltype(true ? L{} : (true ? H{} : T{})) {
    return value < lower ? lower : (value > upper ? upper : value);
}
} // namespace RMath
