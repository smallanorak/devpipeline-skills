# 示例：Spring Boot + K8s 走完五个阶段

一个能跑起来的最小项目：**「订单导出 CSV」**。它不大，但把五个阶段该留的东西都留了——规格、任务清单、测试、容器、K8s 清单、CI。

技术栈：Java 17、Spring Boot 3.2.5、Maven、JUnit 5 + MockMvc、Docker 多阶段构建、K8s Deployment。

## 阶段与产物对照

| 阶段 | 触发的 Skill | 留下的东西 |
| --- | --- | --- |
| 需求分析 | `interview-clarify` → `spec-write` → `task-breakdown` | [docs/specs/order-export.md](docs/specs/order-export.md)（8 条验收标准）、[docs/tasks/order-export.md](docs/tasks/order-export.md)（11 条任务） |
| 代码编码 | `doc-first` → `incremental-build` → `api-contract` | `common/`（统一响应与异常）、`order/`（领域到接口分层） |
| 功能测试 | `tdd` → `functional-verify` → `security-check` | 11 个用例，覆盖 AC-1 到 AC-8 中的 7 条；安全缺口在规格风险项里显式记录 |
| 运维部署 | `ci-cd` → `container-deploy` → `observability` | `Dockerfile`、`k8s/` 四份清单、`ci/github-actions.yml`、Actuator 探针 |
| 问题排查 | `systematic-debug` | 见下方「一次真实排障」 |

## 跑起来

```bash
cd examples/spring-boot-k8s

# 跑测试（11 个用例，全部通过）
mvn test

# 本地启动
mvn spring-boot:run

# 分页查询
curl "http://localhost:8080/api/orders?page=0&size=5&status=PAID"

# 导出 CSV
curl -OJ "http://localhost:8080/api/orders/export.csv?status=PAID"
```

Windows PowerShell 下 `curl` 是别名，用 `curl.exe`。

预期：导出文件 21 行（1 表头 + 20 条已支付订单），Excel 打开中文正常。

## 构建镜像与部署

```bash
# 镜像（固定版本标签，不要用 latest）
docker build -t order-demo:0.1.0 .

# 集群
kubectl apply -f k8s/config.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml   # 可选

kubectl rollout status deploy/order-demo
kubectl port-forward svc/order-demo 8080:80
```

## 这份代码里能看到的纪律

- **验收标准可追溯**：每个测试的 `@DisplayName` 对应规格里的 AC 编号，评审时能直接对表。
- **先红后绿**：`OrderServiceTest` 先写断言再补实现（任务清单 T4 → T5）。
- **接口契约统一**：所有响应都是 `code/message/data`，异常由一处出口转换，不各写各的。
- **失败有明确原因**：未知状态返回 `40001`，超限返回 `40002`，而不是笼统的 500。
- **部署不是黑盒**：探针分 liveness/readiness，资源配置齐全，镜像固定版本，非 root + 只读根文件系统。
- **安全缺口不藏着**：示例没有鉴权，这件事写在规格的风险项和任务清单 T11 里，而不是假装不存在。

## 一次真实排障（`systematic-debug` 的实际用法）

复现：`GET /api/orders/export.csv?status=paid`（小写）返回 400。

1. **复现**：固定输入 `status=paid`，稳定 400；`status=PAID` 正常。
2. **定位**：日志显示 `未知的订单状态：paid`，说明解析发生在大小写比较处，而不是参数绑定。
3. **假设与验证**：改 `OrderStatus.of` 用 `equalsIgnoreCase` 后重跑测试，400 消失。
4. **防护**：补一条小写入参的测试，防止以后改回 `equals`。

第 3 步之前没有去改 Controller、没有动异常出口——因为日志已经指向了解析方法，一次只改一个变量。

## 已知缺口（欢迎 PR）

- 未接入鉴权与角色控制（T11）；
- 示例用内存数据，没有数据库与迁移脚本；
- 没有时间范围筛选；
- 没有 Prometheus 抓取配置与告警规则示例。

这些都是刻意留白：示例的价值在结构，不在功能齐全。补一个也能顺便演示对应 Skill 怎么用。