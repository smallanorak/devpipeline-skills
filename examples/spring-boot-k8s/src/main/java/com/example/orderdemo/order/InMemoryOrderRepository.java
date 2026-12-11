package com.example.orderdemo.order;

import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 内存实现：启动时写入固定种子数据，方便跑示例与写断言。
 */
@Repository
public class InMemoryOrderRepository implements OrderRepository {

    private static final int SEED_COUNT = 60;

    private final List<Order> orders = new ArrayList<>();

    public InMemoryOrderRepository() {
        LocalDateTime base = LocalDateTime.of(2026, 12, 1, 9, 0);
        OrderStatus[] statuses = OrderStatus.values();
        for (int i = 0; i < SEED_COUNT; i++) {
            OrderStatus status = statuses[i % statuses.length];
            orders.add(new Order(
                    String.format("SO20261201%04d", i + 1),
                    "客户" + (char) ('A' + i % 26),
                    BigDecimal.valueOf(99 + i * 10L).setScale(2),
                    status,
                    base.plusHours(i)
            ));
        }
    }

    @Override
    public List<Order> findAll() {
        return List.copyOf(orders);
    }

    @Override
    public List<Order> findByStatus(OrderStatus status) {
        if (status == null) {
            return findAll();
        }
        return orders.stream()
                .filter(o -> o.status() == status)
                .collect(Collectors.toList());
    }

    @Override
    public long count(OrderStatus status) {
        return findByStatus(status).size();
    }
}