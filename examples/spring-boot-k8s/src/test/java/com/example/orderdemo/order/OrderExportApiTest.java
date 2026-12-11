package com.example.orderdemo.order;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasSize;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * 接口层验收测试：直接对应 docs/specs/order-export.md 的验收标准。
 * AC-1 导出列齐全、AC-2 状态过滤、AC-4 非法参数、AC-5 分页。
 */
@SpringBootTest
@AutoConfigureMockMvc
class OrderExportApiTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    @DisplayName("GET /api/orders/export.csv 返回 61 行（1 表头 + 60 条种子数据）")
    void exportReturnsAllRows() throws Exception {
        byte[] body = mockMvc.perform(get("/api/orders/export.csv"))
                .andExpect(status().isOk())
                .andExpect(header().string("Content-Type", containsString("text/csv")))
                .andReturn().getResponse().getContentAsByteArray();

        String csv = new String(body, java.nio.charset.StandardCharsets.UTF_8);
        assertThat(csv).contains("订单号,客户,金额,状态,创建时间");
        assertThat(csv.split("\n")).hasSize(61);
        assertThat(csv).startsWith("\uFEFF"); // Excel 兼容的 UTF-8 BOM
    }

    @Test
    @DisplayName("status=PAID 只导出已支付订单")
    void exportFiltersPaidOrders() throws Exception {
        String csv = mockMvc.perform(get("/api/orders/export.csv").param("status", "PAID"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8);

        String[] lines = csv.split("\n");
        assertThat(lines).hasSize(21); // 60 条数据里 PAID 占三分之一
        assertThat(csv).doesNotContain("已发货").doesNotContain("已取消");
    }

    @Test
    @DisplayName("未知状态返回 400，错误码 40001")
    void exportRejectsUnknownStatus() throws Exception {
        mockMvc.perform(get("/api/orders/export.csv").param("status", "UNKNOWN"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(40001))
                .andExpect(jsonPath("$.data").doesNotExist());
    }

    @Test
    @DisplayName("size 超过 100 返回 400，错误码 40000")
    void listRejectsOversizedPage() throws Exception {
        mockMvc.perform(get("/api/orders").param("size", "500"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(40000));
    }

    @Test
    @DisplayName("分页返回总数与当前页数据")
    void listReturnsPagedResult() throws Exception {
        mockMvc.perform(get("/api/orders").param("page", "1").param("size", "10"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.total").value(60))
                .andExpect(jsonPath("$.data.items", hasSize(10)))
                .andExpect(jsonPath("$.data.items[0].orderNo").value("SO202612010011"));
    }

    @Test
    @DisplayName("状态入参大小写不敏感：status=paid 等同 PAID")
    void exportAcceptsLowercaseStatus() throws Exception {
        String csv = mockMvc.perform(get("/api/orders/export.csv").param("status", "paid"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(java.nio.charset.StandardCharsets.UTF_8);

        assertThat(csv.split("\n")).hasSize(21);
        assertThat(csv).doesNotContain("已发货");
    }

    @Test
    @DisplayName("健康检查探针可用，供 K8s readiness 使用")
    void healthProbeIsReady() throws Exception {
        mockMvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"));
    }
}