# 技术栈默认基线与工程约定

> 本文件是通用默认基线。项目已有专属 skill 或 AGENTS.md 约定时，项目规范优先；与默认基线不一致的项，在 S3.2 详细设计中注明偏离。

## 后端（Java / Spring Boot）

- **JDK**：Java 17。
- **框架**：Spring Boot 3.x；**构建工具**：Maven。
- **分层**：Controller 只做参数校验与转发；Service 承载业务；Mapper 只做数据访问；跨层不反向依赖。
- **包结构**：按项目既有结构（controller / service / mapper / entity / config 等），不擅自调整。
- **错误码**：沿用项目统一错误码与返回包装体；禁止裸 RuntimeException；新增错误码归入既有体系。
- **数据库变更**：按项目迁移脚本规范（如 Flyway 版本脚本）提交，禁止口头 DDL；表结构/索引/缓存变更先写入详细设计。
- **测试**：JUnit 5 + Mockito；新功能补单测，覆盖正常 + 边界 + 异常分支。

## 前端

- **框架**：Vue 3 或 React，Vite 构建。
- **组件库 / 状态管理 / 请求层**：沿用项目既有方案，不引入新依赖除非需求内。
- **命名**：组件 PascalCase，变量/函数 camelCase，常量 UPPER_SNAKE。
- **样式**：沿用项目既有样式方案；表单校验提示位置、按钮权限显隐落点明确。

## 移动端（Android）

- **语言**：Kotlin / Java；后台任务、通知、离线缓存遵循系统规范。

## 工程与仓库命名（各端后缀标准）

同一产品的多端工程共用同一主名，按端追加后缀；目录、Maven artifact、前端工程名统一 kebab-case（小写、连字符分隔）。

| 端形态 | 后缀 | 示例 | 说明 |
|---|---|---|---|
| 后端服务 | `-server` | `<product>-server` | 提供 REST/业务服务的后端进程 |
| 后台管理 Web | `-admin` | `<product>-admin` | 运营/管理端后台页面 |
| 浏览器 H5 / C 端 Web | `-h5` | `<product>-h5` | 浏览器访问的 H5 / Web 前端 |
| 微信 / 支付宝小程序 | `-miniprogram` | `<product>-miniprogram` | 小程序工程 |
| Android 原生 | `-android` | `<product>-android` | 安卓原生应用 |
| iOS 原生 | `-ios` | `<product>-ios` | iOS 原生应用 |
| 组件库 / SDK | `-lib` | `<product>-lib` | 被多端依赖的基础库（按需） |
| 命令行工具 | `-cli` | `<product>-cli` | 独立 CLI（按需） |

**判定与禁用**

- 不使用通用 `-app` 后缀；H5、小程序、Web、原生端都不得挂 `-app`。
- 一个仓库只承载一端；后端不与前端共用一个工程后缀。
- 浏览器 H5 工程禁止挂 `-app` 后缀；原生移动端才按平台用 `-android` / `-ios`。

**配套命名**

- Java 包名：主名去连字符小写，`com.<主名去分隔>.<模块>`，如 `com.readingplatform.statistic`。
- MySQL 业务库名：主名 snake_case，如 `<product>_db`；Redis 键前缀按项目既有方案，形如 `主名:`。
- 历史遗留旧后缀工程（如 `-backend`、旧 `-app`）不强制改名；**新工程一律按本表**，偏离项在 S3.2 详细设计中注明。

## 列表与分页排序（强制）

- **必须显式排序**：所有列表接口、分页查询、滚动加载、下拉选项与导出查询都必须有明确的排序规则，禁止依赖数据库默认返回顺序。
- **唯一键兜底**：排序链最后一项必须是唯一键（通常是主键 `id`），例如 `ORDER BY updated_at DESC, id DESC`、`ORDER BY read_count DESC, id DESC`。只按时间、热度、状态、名称、序号等可重复字段排序属于缺陷。
- **分页一致性**：排序规则必须保证翻页稳定，任意两页之间不得出现同一记录重复或漏记；有用户指定排序时，业务排序键之后仍要追加唯一键兜底。
- **各栈落点**：
  - SQL / JDBC / MyBatis XML：`ORDER BY ... , id DESC`（或 `ASC`）；分组取 TopN 时并列项补充分组键排序。
  - MyBatis-Plus：`orderByDesc(...).orderByDesc("id")`；JPA / Spring Data：`Sort.by(Order.desc("updatedAt"), Order.desc("id"))`。
  - Room / SQLite：`ORDER BY updatedAt DESC, id DESC`。
  - 前端本地排序：比较器在主排序字段相等时继续比较 `id`。
- **验证**：自测与测试必须包含翻页遍历用例，确认总条数、去重后条数一致且相邻页无重复。

## 数据存储与集成

- **数据库**：MySQL / PostgreSQL；**缓存**：Redis。
- **接口**：REST + JSON，错误码统一；接口契约在详细设计中定义路径/入参/出参/兼容边界。

## Git 与提交

- **分支命名**：按项目既有约定（如 `feature/需求号-简述`、`fix/问题号-简述`）。
- **commit 格式**：conventional 前缀 + 动宾结构，平实工程化中文，不用修辞、口号、引号噱头。
  - 示例：`feat: 新增 FAQ 分页查询接口`、`fix: 修复租户查询遗漏隔离条件`、`refactor: 抽取签名校验公共方法`。
  - 允许前缀：`feat / fix / refactor / docs / test / chore / perf`。
- **MR/PR 描述**：写清「改了什么、为什么、怎么验证」，让评审人不看对话也能懂。
- **最小改动**：一个 MR 只做一件事，不顺手重构无关代码。

## 安全基线（通用）

- 密钥、AppSecret 只存配置/密钥管理，禁止硬编码、禁止打日志。
- SQL 参数化；外部输入校验；输出转义；越权点人工复核。
- 敏感数据（身份证、手机号、密钥）日志脱敏；鉴权、租户隔离、输入校验、越权口子必须人工复核。

## 工程与可观测

- 日志可观测，依赖最小化；关键链路留可定位日志（traceId 贯穿，按项目规范）。
- 发布与回滚位在详细设计中写明；健康检查与核心链路冒烟纳入 S6。
