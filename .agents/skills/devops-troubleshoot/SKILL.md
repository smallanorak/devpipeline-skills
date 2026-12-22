---
name: devops-troubleshoot
description: 基础设施与部署故障排查。当 K8s、Docker、容器、CI、数据库出现运行故障时使用。按现象分类快速定位（Pod OOMKilled、CrashLoopBackOff、网络 CNI、Istio、PV 挂载、504、CI 失败、DB 死锁），先恢复服务再根治。不适用于业务逻辑 bug（走 systematic-debug）；不替代厂商支持。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: troubleshooting
  version: 0.4.0
---

# 基础设施故障排查（devops-troubleshoot）

## 何时触发

- Pod 起不来、反复重启、服务不通、CI 挂了、数据库异常。
- 线上环境类故障，区别于业务逻辑 bug。

## 先止血

- 优先恢复服务：回滚版本、扩容、切流量、降级；根因排查另开任务。
- 保留现场：先抓日志、describe、事件、指标，再动环境。

## 分类速查

| 现象 | 先查 |
| --- | --- |
| Pod OOMKilled / 内存暴涨 | 内存 limit、内存泄漏、缓存无界、大查询 |
| CrashLoopBackOff | 启动命令、配置、依赖服务未就绪、探针过严 |
| Pod Pending | 资源不足、节点污点、PV 未绑定、调度限制 |
| 网络不通 / 504 | Service/Endpoint、CNI、NetworkPolicy、Istio 规则、DNS |
| PV 挂载失败 | 存储类、权限、容量、挂载路径冲突 |
| CI 失败 | 哪一步失败、依赖版本、缓存、权限、超时 |
| DB 死锁/慢查询 | 锁等待、事务范围、缺索引、长事务 |

## 排查动作

- `kubectl describe pod` 看事件；`kubectl logs` 看前后段日志；`kubectl get events`。
- 对照 `observability` 的指标看是突发还是渐变。
- 每次只验证一个假设，记录结论。

## 禁止

- 一上来删 Pod / 重启集群碰运气。
- 不保留现场就重建。
- 止血后不追根因、不留监控。
