# AI 开发规则 / Single Writer

范围：仅本仓库 lulu-niuma/niuma-openwrt 和配套 lulu-niuma/niuma-ponwrt。不得访问其他仓库、组织私有项目、无关服务器、远程控制环境或凭据。

## 交接与写入约定（2026-12-22，北京时间）
- 当前唯一开发者：ChatGPT（所有者已要求从 Muse AI 接回开发）。Muse 停止施工；其他代理不得并行写入。如需换人，先更新本文件及 docs/CURRENT_HANDOFF.md。
- 本约定是人工协作锁，不是 GitHub 技术锁。每次开始先核对当前 PR 最新 head、工作分支、未处理检查及其他提交；如有未知写入，停止写入并报告，不覆盖别人的提交。
- PR #2/#3/#4 已合并；从主分支 575590023d21847c655e66a968377fd39eb274bb 续接 work/pilot-deployment-package-20261222，仅交付 P0 登录部署包；不另起重复平台，不重写历史，不 force push。固件后端只在确有需要且经用户授权时进入独立工作分支；不直接改固件 main。
- 每轮完成实际代码、测试、提交及交接更新。用 commit SHA、PR、run ID 作为证据。失败要记录原因、修复和复测结果；不能验证就标为待验证。不要只汇报计划。
- 遵守用户授权及连接器权限；不得绕过批准、泄露 Token。合并、生产部署、公开编译、Release 发布和真机刷写须经用户明确批准；自动测试成功不等于批准。

## 固定工程约束
- 平台支持 x86/64 官方 ImageBuilder 与 TYFZA1 独立 PonWRT 专用构建。设备、ABI、软件包源和升级包严格隔离。
- 源码编译、APK、快速打包及测试使用 GitHub 标准托管免费 Runner（ubuntu-24.04）。不使用家庭主机或付费 Runner，不增加服务器费用；生产 HTTPS 后端的承载方案另行确认。
- 普通用户每天 2 次新构建，北京时间零点重置；管理员不限额；已验证缓存下载不扣额（实际缓存豁免尚未部署）。VIP/收费未开放。遵守 GitHub Actions 条款、并发和额度限制。
- 默认 owner-only，普通用户、匿名提交和生产调度保持关闭；不能为演示解除开关。OAuth 登录凭据与独立调度凭据必须分离，绝不提交真实密钥、Token、会话、设备身份、校准数据或未审查资源。公开仓库的文档和日志也不放这些内容。
- 禁止自动重试结果不确定的 dispatch；先原子预留/认领，再核对 run ID，确知未提交才能退款。编译成功、离线检查、真机验收及正式发布分别标记。
- 不重复已验收的全量编译、资源归档、两种重组任务；仅按确切变更进行必要回归。
- 不自动刷机，不覆盖正式 Release，不更改 U-Boot/PON/射频校准及原厂身份，不混刷。stable OTA 清单保持空/禁用，直到真机、安全与发布验收完成。
- 不擅自提升 GitHub 权限、访问或修改其他项目。Write 权限不是技术隔离所有工作流秘密的保证；涉及敏感工作流、资源及生产密钥由仓库所有者审核。

## 阅读顺序
1. docs/CURRENT_HANDOFF.md
2. docs/ROADMAP.md
3. docs/TEST_STATUS.md
4. docs/BUILD_PIPELINE.md（历史记录，后续条目覆盖早期状态）
5. docs/OWNER_PILOT_DEPLOYMENT.md、catalog/build-policy.json 和实际源码。
