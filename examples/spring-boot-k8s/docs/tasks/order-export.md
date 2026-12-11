# 任务清单：订单导出

> 由 `task-breakdown` 产出。每条任务 10–30 分钟粒度，带完成判定。
> 勾选状态对应实际提交历史。

- [x] **T1 统一响应与异常出口**（AC-4）
  范围：`common/ApiResponse`、`common/BizException`、`common/GlobalExceptionHandler`
  完成判定：业务异常返回 400 + 业务码；未知异常返回 500 且不含堆栈。
  提交：`feat(common): 增加统一响应包裹与异常出口`

- [x] **T2 订单实体与状态枚举**（AC-1）
  范围：`order/Order`、`order/OrderStatus`
  完成判定：状态含 label，可按字符串大小写不敏感解析。

- [x] **T3 仓储接口与内存实现**（AC-1）
  范围：`order/OrderRepository`、`order/InMemoryOrderRepository`
  完成判定：返回 60 条确定种子数据，按状态过滤结果数正确。

- [x] **T4 先写导出失败测试**（AC-1、AC-3）
  范围：`OrderServiceTest`
  完成判定：测试先红（无实现），再绿；覆盖表头、数值格式、逗号转义。

- [x] **T5 实现 CSV 导出**（AC-1、AC-3、AC-6）
  范围：`order/OrderService#exportCsv`
  完成判定：UTF-8 BOM 开头；含逗号字段用双引号包裹。

- [x] **T6 列表分页查询**（AC-5、AC-8）
  范围：`order/OrderService#list`、`order/OrderController`
  完成判定：size > 100 返回 400；越界页返回空列表且 total 正确。

- [x] **T7 导出接口与下载头**（AC-2、AC-4）
  范围：`order/OrderController#export`
  完成判定：返回 `text/csv`、`Content-Disposition: attachment`、文件名带日期。

- [x] **T8 探针与优雅停机**（AC-7）
  范围：`application.yml`
  完成判定：`/actuator/health/liveness`、`/actuator/health/readiness` 返回 UP。

- [x] **T9 容器化**（部署阶段）
  范围：`Dockerfile`、`.dockerignore`
  完成判定：多阶段构建、非 root、健康检查、镜像不含源码。

- [x] **T10 K8s 清单**（部署阶段）
  范围：`k8s/*.yaml`
  完成判定：探针齐全、资源限制、镜像固定版本、密钥走 Secret。

- [ ] **T11 接入鉴权**（P1，未做）
  范围：Spring Security + 角色校验
  完成判定：未登录访问导出接口返回 401；无权限角色返回 403。
  说明：示例有意留空，对应规格里「鉴权缺失」风险项。