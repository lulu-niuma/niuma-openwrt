# 编译平台状态与规则

## 后端
- x86/64：官方 OpenWrt 25.12.6 ImageBuilder，文件 SHA256 在工作流中固定校验。编译仅输出测试 Artifact。
- TYFZA1：独立 PonWRT 源码后端，固定 OpenWrt、PON overlay、运行时输入与签名流程。只在专用分支测试自选插件。

## 当前验证
- x86 首轮基础/诊断构建：成功。
- x86 自选包构建（htop、iperf3、curl、luci-app-ddns）：成功；工作流检查每个输出 manifest 中包含请求包。
- TYFZA1 原版 build_only：进行中。
- TYFZA1 PassWall 1 + Xray-only profile：在 `work/tyfza1-passwall1-xray` 分支进行中。
- 尚未完成 x86 真机启动或 TYFZA1 真机刷机验收。

## PassWall 试验配置
PassWall 前端及核心仓库均固定到 commit：
- passwall_luci: `ed2cd8f461e1b120384430ebd9b7d6f10979b5fc`
- passwall_packages: `c64fa3fe4454989e709855d18fd2a4392351fdf5`

最小试验方案仅启用 PassWall 1 + Xray-core；关闭 Sing-box、SmartDNS、HAProxy、GeoView、其他重复核心及插件。保留 TYFZA1 原生驱动、PON 数据与硬件加速配置。若编译成功，还必须检查 rootfs/UBI 容量、软件包签名、升级空间、DNS/防火墙兼容，再进行设备测试。

## 安全约束
- 不自动刷机、不覆盖正式 Release。
- 不对不同板型混用镜像。
- 不修改 U-Boot、PON 光口校准、原厂身份或射频校准。
- 公开仓库不接收匿名编译任务，不在静态网页保存访问令牌。
- 任何插件标记为 build-verified 仅代表编译/manifest 验证，不代表真机运行验证。
