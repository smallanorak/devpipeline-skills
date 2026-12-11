package com.example.orderdemo.common;

/**
 * 统一响应包裹：所有接口返回 code / message / data 三段。
 * 约定见 docs/specs/order-export.md 的「接口草案」。
 */
public record ApiResponse<T>(int code, String message, T data) {

    public static <T> ApiResponse<T> ok(T data) {
        return new ApiResponse<>(0, "ok", data);
    }

    public static <T> ApiResponse<T> fail(int code, String message) {
        return new ApiResponse<>(code, message, null);
    }
}