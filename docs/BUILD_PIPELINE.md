# 编译平台状态与规则

## 后端
- x86/64：官方 OpenWrt 25.12.6 ImageBuilder，文件 SHA256 在工作流中固定校验。编译仅输出测试 Artifact。
- TYFZA1：独立 PonWRT 源码后端，固定 OpenWrt、PON overlay、运行时输入与签名流程。只在专用分支测试自选插件。

## 当前验证
- x86 首轮基础/诊断构建：成功。
- x86 自选包构建（htop、iperf3、curl、luci-app-ddns、tcpdump）：成功；工作流检查每个输出 manifest 中包含请求包。
- TYFZA1 原版 build_only：完成；30,300,474 字节 sysupgrade，离线验收通过，495 个 APK 已盘点。
- TYFZA1 PassWall 1 + Xray-only profile：在 `work/tyfza1-passwall1-xray` 分支进行中。
- x86 QEMU BIOS/ext4 启动、六个软件包及虚拟机内部 LuCI 已验证；宿主转发 HTTP 403，真机未验收。TYFZA1 真机未验收。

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

## 上游更新监控（2026-12-21）
- PassWall LuCI 与 PassWall packages 两个固定 commit 均与其上游默认分支最新提交一致。
- OpenWrt 主仓已有新提交，当前固件仍固定在 79bc56cb7483bc716da07c369530b792631904b4；更新审查单见 https://github.com/lulu-niuma/niuma-openwrt/issues/1 。
- 发现更新只通知，不自动改源码锁定、不自动合并。先在独立分支跑完整 TYFZA1 回归，再决定是否升级。

## 用户额度与任务一致性

所有构建和测试使用 GitHub 标准托管 Runner；普通用户计划每天 3 次，北京时间零点重置，缓存不扣额度。`prototype/admission.py` 为离线事务原型，不是已部署的用户 API。任务申请先预留额度；确知未被 GitHub 接受时才能释放；超时或未知结果保持预留，必须核对 run ID，禁止盲目重发。正式用户身份、持久化后端、可信调度器、实际缓存验证尚未接入，当前仅管理员提交，VIP 收费未开放。

## 网站在线验收

GitHub Pages 实际 HTTP 页面、495 个 APK 目录与额度规则文件已通过 GitHub Runner 在线验收（run 50839448931，artifact 17454777273）。网页 JS 模拟回归通过（50838410176）；不等于真实浏览器交互端到端验收或用户系统上线。当前仍仅管理员触发，普通用户每日 3 次额度为已测试但未部署的原型。
