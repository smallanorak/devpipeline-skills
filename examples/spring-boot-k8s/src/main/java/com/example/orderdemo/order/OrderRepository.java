package com.example.orderdemo.order;

import java.util.List;

/** 订单查询端口。示例给内存实现，真实项目换成 JPA / MyBatis 实现即可。 */
public interface OrderRepository {

    List<Order> findAll();

    /** status 为 null 表示不过滤。 */
    List<Order> findByStatus(OrderStatus status);

    long count(OrderStatus status);
}