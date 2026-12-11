package com.example.orderdemo.order;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * 导出逻辑的单元测试：覆盖正常路径与 CSV 转义边界。
 * 对应验收标准 AC-1（导出列齐全）、AC-3（含特殊字符不串列）。
 */
class OrderServiceTest {

    private static Order order(String no, String customer, OrderStatus status) {
        return new Order(no, customer, new BigDecimal("128.50"), status,
                LocalDateTime.of(2026, 12, 1, 10, 0));
    }

    private static OrderService serviceWith(List<Order> orders) {
        OrderRepository stub = new OrderRepository() {
            @Override
            public List<Order> findAll() {
                return orders;
            }

            @Override
            public List<Order> findByStatus(OrderStatus status) {
                if (status == null) {
                    return orders;
                }
                return orders.stream().filter(o -> o.status() == status).toList();
            }

            @Override
            public long count(OrderStatus status) {
                return findByStatus(status).size();
            }
        };
        return new OrderService(stub);
    }

    @Test
    @DisplayName("导出包含表头与全部数据行，数值与时间格式符合规格")
    void exportContainsHeaderAndRows() {
        String csv = serviceWith(List.of(
                order("SO1", "张三", OrderStatus.PAID),
                order("SO2", "李四", OrderStatus.SHIPPED)
        )).exportCsv(null);

        String[] lines = csv.split("\n");
        assertThat(lines).hasSize(3);
        assertThat(lines[0]).contains("订单号,客户,金额,状态,创建时间");
        assertThat(lines[1]).isEqualTo("SO1,张三,128.50,已支付,2026-12-01 10:00:00");
        assertThat(lines[2]).contains("已发货");
    }

    @Test
    @DisplayName("客户名含逗号时用双引号包裹，不破坏列结构")
    void exportEscapesCommaInField() {
        String csv = serviceWith(List.of(order("SO1", "张三,上海分公司", OrderStatus.PAID))).exportCsv(null);

        assertThat(csv).contains("\"张三,上海分公司\"");
        assertThat(csv.split("\n")[1]).startsWith("SO1,\"张三,上海分公司\",128.50");
    }

    @Test
    @DisplayName("按状态过滤只导出对应状态")
    void exportFiltersByStatus() {
        String csv = serviceWith(List.of(
                order("SO1", "张三", OrderStatus.PAID),
                order("SO2", "李四", OrderStatus.CANCELLED)
        )).exportCsv("PAID");

        String[] lines = csv.split("\n");
        assertThat(lines).hasSize(2);
        assertThat(lines[1]).contains("SO1").doesNotContain("SO2");
    }

    @Test
    @DisplayName("未知状态抛业务异常，错误码 40001")
    void exportRejectsUnknownStatus() {
        OrderService service = serviceWith(List.of(order("SO1", "张三", OrderStatus.PAID)));

        assertThatThrownBy(() -> service.exportCsv("UNKNOWN"))
                .isInstanceOf(com.example.orderdemo.common.BizException.class)
                .hasMessageContaining("未知的订单状态");
    }

    @Test
    @DisplayName("分页越界返回空列表而不是抛异常")
    void listHandlesPageBeyondRange() {
        OrderService.PageResult result = serviceWith(List.of(order("SO1", "张三", OrderStatus.PAID)))
                .list(5, 20, null);

        assertThat(result.items()).isEmpty();
        assertThat(result.total()).isEqualTo(1);
    }
}