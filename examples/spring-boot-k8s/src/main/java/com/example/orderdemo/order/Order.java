package com.example.orderdemo.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 订单实体（示例用内存数据，真实项目换成 JPA/MyBatis 实体）。 */
public record Order(String orderNo,
                    String customer,
                    BigDecimal amount,
                    OrderStatus status,
                    LocalDateTime createdAt) {
}