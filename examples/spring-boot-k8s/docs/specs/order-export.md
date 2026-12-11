# 规格：订单导出（order-export）

> 本文件是 `interview-clarify` 澄清后由 `spec-write` 产出的示例物。真实项目里它是代码评审和验收的依据。

## 1. 问题与范围

**问题**：运营每周要手工在后台翻页复制订单，统计已支付订单的销售额，一次约 1 小时且容易漏。

**目标使用者**：运营人员（约 20 人），每周 1–3 次。

**本期做**：
- 按状态筛选后导出 CSV；
- 后台分页查询订单列表（导出的前置能力）。

**本期不做（Out of Scope）**：
- 不做 Excel 多 sheet、不做图表；
- 不做导出任务队列/异步下载（当前数据量用同步导出足够）；
- 不做按时间范围筛选（下期，见风险）。

## 2. 用户故事

- 作为运营，我希望能只看已支付订单，以便核对本周销售额。
- 作为运营，我希望能把筛选结果导出成文件，以便贴进报表。
- 作为运营，我希望导出失败时看到明确原因，以便知道该缩小范围还是找技术支持。

## 3. 数据模型

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| orderNo | string | 唯一，20 位 | 订单号 |
| customer | string | 非空，≤64 | 客户名，可能含逗号 |
| amount | decimal(12,2) | ≥0 | 金额，两位小数 |
| status | enum | PAID/SHIPPED/CANCELLED | 订单状态 |
| createdAt | datetime | 非空 | 创建时间 |

## 4. 用户流程

**主流程**：进入订单页 → 选状态 → 列表按状态刷新 → 点「导出」→ 浏览器下载 `orders-<今天>.csv` → Excel 打开无乱码。

**异常流程**：
- 状态参数非法 → 返回 400 与可读原因；
- 导出结果超过 5 万行 → 返回 400，提示先缩小范围；
- 服务异常 → 返回 500 与通用提示，不暴露堆栈。

## 5. 接口草案

`GET /api/orders?page=0&size=20&status=PAID`

```json
{ "code": 0, "message": "ok",
  "data": { "items": [ ... ], "total": 20, "page": 0, "size": 20 } }
```

`GET /api/orders/export.csv?status=PAID` → `text/csv`，带 `Content-Disposition: attachment`，UTF-8 BOM。

**错误码**：`0` 成功；`40000` 参数不合法；`40001` 未知状态；`40002` 导出行数超限；`50000` 服务内部错误。

**非功能**：5 万行以内导出 P95 ≤ 3s；列表 P95 ≤ 500ms；接口需登录态（示例未接入鉴权，见风险）。

## 6. 验收标准

| 编号 | 优先级 | 标准 | 对应实现 |
| --- | --- | --- | --- |
| AC-1 | P0 | 导出包含表头「订单号,客户,金额,状态,创建时间」与全部匹配行 | `OrderServiceTest#exportContainsHeaderAndRows`、`OrderExportApiTest#exportReturnsAllRows` |
| AC-2 | P0 | 传 status 只导出该状态订单 | `OrderExportApiTest#exportFiltersPaidOrders` |
| AC-3 | P0 | 字段含逗号/引号时 CSV 不串列 | `OrderServiceTest#exportEscapesCommaInField` |
| AC-4 | P0 | 未知状态返回 400 + code 40001 | `OrderServiceTest#exportRejectsUnknownStatus`、`OrderExportApiTest#exportRejectsUnknownStatus` |
| AC-5 | P0 | 分页 size > 100 返回 400 + code 40000 | `OrderExportApiTest#listRejectsOversizedPage` |
| AC-6 | P1 | Excel 打开中文不乱码（UTF-8 BOM） | `OrderExportApiTest#exportReturnsAllRows` |
| AC-7 | P1 | 就绪探针可被 K8s 使用 | `OrderExportApiTest#healthProbeIsReady` |
| AC-8 | P2 | 分页越界返回空列表而非报错 | `OrderServiceTest#listHandlesPageBeyondRange` |

## 7. 风险与开放问题

- **鉴权缺失**：示例未接入登录鉴权，真实项目必须补（否则任何人可导出全量订单），见 `security-check`。
- **同步导出上限**：数据量增长到百万级后需改异步任务 + 对象存储下载链接。
- **时间范围筛选**：本期未做，数据量上来后运营会需要。
- **多租户隔离**：示例单租户，接入多租户时查询必须带租户条件。