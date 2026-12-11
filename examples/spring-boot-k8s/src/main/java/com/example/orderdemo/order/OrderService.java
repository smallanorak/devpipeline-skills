package com.example.orderdemo.order;

import com.example.orderdemo.common.BizException;
import org.springframework.stereotype.Service;

import java.time.format.DateTimeFormatter;
import java.util.List;

@Service
public class OrderService {

    /** 导出上限：超过就要求缩小范围，避免一次拉全表把内存打满。 */
    private static final int EXPORT_LIMIT = 50_000;

    private static final String CSV_HEADER = "订单号,客户,金额,状态,创建时间";
    private static final DateTimeFormatter TIME_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");
    /** Excel 打开 UTF-8 CSV 需要 BOM，否则中文乱码。 */
    private static final String UTF8_BOM = "\uFEFF";

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public PageResult list(int page, int size, String status) {
        OrderStatus parsed = parseStatus(status);
        List<Order> all = repository.findByStatus(parsed);
        int from = Math.min(page * size, all.size());
        int to = Math.min(from + size, all.size());
        return new PageResult(all.subList(from, to), all.size(), page, size);
    }

    public String exportCsv(String status) {
        OrderStatus parsed = parseStatus(status);
        List<Order> rows = repository.findByStatus(parsed);
        if (rows.size() > EXPORT_LIMIT) {
            throw new BizException(40002,
                    "导出行数超过 " + EXPORT_LIMIT + " 行，请先筛选状态或缩小时间范围");
        }

        StringBuilder sb = new StringBuilder(UTF8_BOM).append(CSV_HEADER).append('\n');
        for (Order o : rows) {
            sb.append(escape(o.orderNo())).append(',')
                    .append(escape(o.customer())).append(',')
                    .append(o.amount().toPlainString()).append(',')
                    .append(o.status().getLabel()).append(',')
                    .append(o.createdAt().format(TIME_FMT)).append('\n');
        }
        return sb.toString();
    }

    private OrderStatus parseStatus(String status) {
        if (status == null || status.isBlank()) {
            return null;
        }
        return OrderStatus.of(status)
                .orElseThrow(() -> new BizException(40001, "未知的订单状态：" + status));
    }

    /** CSV 转义：字段含逗号、引号、换行时用双引号包裹，内部引号翻倍。 */
    private static String escape(String raw) {
        if (raw == null) {
            return "";
        }
        if (raw.contains(",") || raw.contains("\"") || raw.contains("\n")) {
            return "\"" + raw.replace("\"", "\"\"") + "\"";
        }
        return raw;
    }

    public record PageResult(List<Order> items, long total, int page, int size) {
    }
}