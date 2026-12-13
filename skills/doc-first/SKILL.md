---
name: doc-first
description: 文档先行核对。当使用框架、SDK、中间件或不熟悉的 API 写代码前使用。先查官方文档确认真实用法、版本差异与参数，再动手写，避免凭模型记忆写出过时或错误的调用。不适用于语言标准库常识 API 与团队已有稳定封装的用法。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: coding
  version: 0.3.0
---

# 文档先行核对（doc-first）

## 何时触发

- 调用 Spring / Spring Boot / MyBatis / Seata / Nacos / Redis / K8s 等框架或中间件。
- 使用不熟悉的第三方 SDK、新 API、新版本特性。
- 报错信息指向某个框架用法存疑。

## 做法

1. **先定位官方来源**：官方文档、官方 API 参考、当前使用版本的 release note。
2. **核对三点**：方法/注解是否存在、参数与默认值、版本是否兼容（版本差异最容易踩坑）。
3. **记录依据**：在代码注释或规格里注明参考的文档版本，便于后人追溯。
4. **再写代码**：确认后实现，不凭印象写已废弃的 API。

## 典型坑（Java 后端）

- 注解/配置项在新版本改名或废弃。
- 事务、分布式事务（Seata）传播行为与隔离级别配置。
- 连接池、序列化、超时参数默认值。
- K8s manifest 字段随版本变更。

## 禁止

- 不查文档直接套用旧版本写法。
- 把搜索到的博客二手结论当权威，优先官方。
- 为了"能跑"堆一堆试错配置而不弄清原因。
