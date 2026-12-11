package com.example.orderdemo.order;

import java.util.Arrays;
import java.util.Optional;

/** 订单状态。对外展示用 label，落库/入参用 name。 */
public enum OrderStatus {

    PAID("已支付"),
    SHIPPED("已发货"),
    CANCELLED("已取消");

    private final String label;

    OrderStatus(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }

    public static Optional<OrderStatus> of(String raw) {
        return Arrays.stream(values())
                .filter(s -> s.name().equalsIgnoreCase(raw))
                .findFirst();
    }
}