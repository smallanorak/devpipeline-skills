---
name: container-deploy
description: 容器化与部署配置。当编写 Dockerfile、K8s manifest、编排部署时使用。产出可复现、健康检查齐全、资源受限、密钥不入镜像的部署配置，遵循基础设施即代码。不适用于本地开发环境搭建；不涉及云厂商专有编排细节。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: deploy
  version: 0.4.0
---

# 容器化与部署（container-deploy）

## 何时触发

- 写 Dockerfile、docker-compose、K8s Deployment/Service/Ingress。
- 把服务搬到容器或 K8s 集群。

## Dockerfile 要点

- 多阶段构建，运行镜像只含运行时，不带构建工具与源码。
- 固定基础镜像版本，不裸用 `latest`。
- 非 root 用户运行；暴露端口与健康检查。
- 层缓存友好，依赖拷贝放前面。

## K8s manifest 要点

- 资源请求/限制（requests/limits）都配，避免抢占与 OOM。
- 就绪/存活探针（readiness/liveness）配置合理，避免过早流量或死循环重启。
- 环境变量与密钥分开：敏感值用 Secret，普通配置用 ConfigMap。
- 副本、滚动更新策略、优雅终止（terminationGracePeriodSeconds）。

## 基础设施即代码

- 所有部署配置入库版本管理，可复现、可评审。
- 密钥走 Secret / 外部 secret manager，不写进镜像或 manifest 明文。

## 禁止

- 镜像里硬编码密码或环境地址。
- 不配探针导致流量打到未就绪实例。
- 生产用 `latest` 或无版本标签。
