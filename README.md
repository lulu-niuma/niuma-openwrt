# 牛马 OpenWrt 编译平台

**在线入口：** https://lulu-niuma.github.io/niuma-openwrt/

本项目为管理员自用的 OpenWrt 固件编译平台，先支持 x86/64 官方 ImageBuilder 与 TYFZA1 专用 PonWRT 源码后端。当前通过 GitHub Actions 手动编译，不在浏览器保存 GitHub Token，也不接受匿名编译任务。

## 仓库结构

- `catalog/devices.json`：设备、编译后端及验证状态。
- `catalog/plugins.json`：插件目录及兼容状态。
- `catalog/builds.json`：公开编译记录及运行状态。
- `catalog/build-policy.json`：GitHub 托管 Runner、计划中的用户额度及开放条件。
- `index.html`：中文静态平台入口。
- `.github/workflows/build-x86.yml`：x86/64 ImageBuilder 工作流。
- `docs/BUILD_PIPELINE.md`：编译架构、插件试验及安全规则。

TYFZA1 的底层驱动、PON/ONU、原厂数据与专用构建脚本保留在独立仓库：[lulu-niuma/niuma-ponwrt](https://github.com/lulu-niuma/niuma-ponwrt)。

## 当前状态

- x86/64 OpenWrt 25.12.6：基础及诊断配置构建通过；自选软件包构建及 manifest 校验通过。
- TYFZA1：原版基线构建与 PassWall 1 + Xray-only 测试分支独立验证中。
- 所有构建产物均为测试用途；编译通过不等于设备启动、网络性能或光口验收通过。

## 上游更新

- `.github/workflows/check-upstreams.yml` 每周检查 OpenWrt 与 PassWall 固定源码的上游提交。
- 检测到更新只创建待处理 Issue，不自动改 pin、不自动合并、不自动发布固件。

## 安全边界

不自动刷机、不自动覆盖正式 Release、不跨设备使用固件、不修改 U-Boot 或 PON/射频校准数据。第三方 feed 固定到具体 commit；软件包在完成依赖、容量、签名和真机测试前，不标记为正式支持。

## 用户指定的构建与额度规则

- 本项目（独立于 NXP）的完整源码编译、软件包编译、ImageBuilder 打包和测试均使用 GitHub 标准托管 Runner；不使用家中主机作为构建节点，不启用付费 Runner。
- 普通用户计划每日最多提交 2 次新构建；当前仍仅管理员可提交，账户与原子额度检查原型尚未正式接入。暂定按北京时间自然日统计，直接下载缓存不消耗额度。
- VIP 不限每日次数仅为拟议规则，不开放收费打包或承诺免排队；GitHub Actions 有并发限制及商业服务用途限制。先核实条款与授权，禁止绕过限制。具体见 `catalog/build-policy.json`。
