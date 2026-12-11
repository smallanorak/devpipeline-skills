package com.example.orderdemo.common;

/** 业务异常：带业务码，统一由 GlobalExceptionHandler 转成 400 + 错误体。 */
public class BizException extends RuntimeException {

    private final int code;

    public BizException(int code, String message) {
        super(message);
        this.code = code;
    }

    public int getCode() {
        return code;
    }
}