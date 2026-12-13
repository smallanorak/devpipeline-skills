---
name: observability
description: 可观测性与上线监控。当为服务加日志、指标、链路追踪或准备上线时使用。结构化日志、RED 指标（请求率/错误率/延迟）、关键链路可追踪，并配告警与回滚预案，出问题能在用户之前发现。不适用于监控平台选型与容量规划。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: deploy
  version: 0.4.0
---

# 可观测性（observability）

## 何时触发

- 新服务上线前、给现有服务补监控。
- 排障时需要从日志/指标定位问题。

## 三大支柱

1. **结构化日志**：JSON 格式，带 traceId、租户、用户、时间；不打印敏感数据；级别合理。
2. **指标（RED）**：请求 Rate、错误 Errors、延迟 Duration（P50/P95/P99）；资源（CPU/内存/连接池）。
3. **链路追踪**：跨服务传递 traceId，关键调用埋点，能串起一次请求经过哪些服务。

## 告警与预案

- 关键指标设阈值告警（错误率突增、P99 飙升、Pod 反复重启、OOM）。
- 上线前准备：监控看板、告警接收人、回滚命令、降级开关。
- 告警要可行动，避免噪音轰炸。

## 上线检查

- 确认日志能采集、指标有看板、告警已接通。
- 灰度/分批发布，先小流量观察指标再全量。

## 禁止

- 上线只看"启动成功"，不看错误率。
- 日志里打印敏感信息。
- 告警无人接收或只告警不处置。

## 详细清单

四个黄金信号、SLI/SLO 写法、告警四级分档与上线前三样：[references/slo-alerting.md](references/slo-alerting.md)。
