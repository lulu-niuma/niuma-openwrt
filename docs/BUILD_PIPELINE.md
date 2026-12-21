# 编译平台状态与规则

## 后端
- x86/64：官方 OpenWrt 25.12.6 ImageBuilder，文件 SHA256 在工作流中固定校验。编译仅输出测试 Artifact。
- TYFZA1：独立 PonWRT 源码后端，固定 OpenWrt、PON overlay、运行时输入与签名流程。只在专用分支测试自选插件。

## 当前验证
- x86 首轮基础/诊断构建：成功。
- x86 自选包构建（htop、iperf3、curl、luci-app-ddns、tcpdump）：成功；工作流检查每个输出 manifest 中包含请求包。
- TYFZA1 原版 build_only：完成；30,300,474 字节 sysupgrade，离线验收通过，495 个 APK 已盘点。
- TYFZA1 PassWall 1 + Xray-only profile：已编译成功并通过离线验收，sysupgrade 40,192,314 字节。实际设备容量、FIT 签名真实性、启动、PON 和联网尚待验收。专用 ImageBuilder 正在构建（50834093692）。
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

所有构建和测试使用 GitHub 标准托管 Runner；普通用户计划每天 2 次，北京时间零点重置，缓存不扣额度。`prototype/admission.py` 为离线事务原型，不是已部署的用户 API。任务申请先预留额度；确知未被 GitHub 接受时才能释放；超时或未知结果保持预留，必须核对 run ID，禁止盲目重发。正式用户身份、持久化后端、可信调度器、实际缓存验证尚未接入，当前仅管理员提交，VIP 收费未开放。

## 网站在线验收

GitHub Pages 实际 HTTP 页面、495 个 APK 目录与额度规则文件已通过 GitHub Runner 在线验收（run 50839448931，artifact 17454777273）。网页 JS 模拟回归通过（50838410176）；不等于真实浏览器交互端到端验收或用户系统上线。当前仍仅管理员触发，该次验收使用旧版每日 3 次规则；现已改为每日 2 次，待新一轮验收。

## 当前范围锁定

仅完成五项：TYFZA1 定制版验收、专用 ImageBuilder 快速打包、在线平台设备/插件/下载流程、用户系统（普通用户每天 2 次）、在线升级（检测、下载、校验、用户确认）。其他功能暂缓。所有构建继续使用 GitHub 标准托管 Runner。OTA 原型已通过自动测试，但尚未内置固件；stable 清单为空，不得将测试 Artifact 作为正式 OTA 更新。真机验收先由用户备份并执行只读型号、容量及 `sysupgrade -T` 检查，不自动刷机。

定制版产物：https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50819566336/artifacts/17452834715 （限期测试 Artifact）；独立验收：https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50840821788 。

## OTA 设备端校验进度

`prototype/device/niuma-ota-preflight.sh` 已在 GitHub Runner 通过真实固定版本 OpenWrt jsonfilter 与 OpenSSL 的 11 项主机集成测试（50843549029）。sysupgrade 为严格限定 `-T` 的测试替身，不代表真机验收。尚未验证目标设备 openssl 命令依赖、密钥部署和下载/UI；不执行刷机，stable 清单保持禁用。当前 ImageBuilder 编译不变更。

## 浏览器在线验收及两次额度联合测试

- 已部署站点的真实 Chromium 1280px 与 360px 视口交互测试通过（50849646183）：选包、复制、495 个 APK 搜索、下载/报告链接、额度文字、状态刷新与页面横向溢出检查。未提交真实编译任务，不代表用户身份与后台已上线。
- 每日 2 次额度及请求规范化联合测试通过（50846701037，34 项 Python 测试及网页模拟测试）；真实用户认证、调度器、持久化后端及不可变软件包锁定仍未接入。
- 网站已部署的 2 次额度规则和 495 APK 目录实际 HTTP 验收通过（50845432838）。
- TYFZA1 ImageBuilder 尚在原任务 50834093692 编译；成功产出后按既有 repack 工作流验证，不重复全量编译。

## 用户系统与调度联合验收

GitHub 登录适配器 8 项模拟提供方测试通过（50854298097）；登录身份与原子额度联合测试通过（50855702523），同一 GitHub 数字 ID 跨会话共享每日 2 次额度。调度模块新增一次性原子认领，网络 I/O 前记录 uncertain，防止进程崩溃或并发重复 dispatch。6 项调度模拟测试通过（50856179361，共 52 项 Python 测试）。2026-03-10 GitHub REST API 文档已核对其 workflow_run_id/run_url/html_url 响应结构。未进行真实登录或真实用户调度；需要 OAuth 应用、HTTPS 持久化服务、独立最小权限调度凭据、不可变 workflow/tag 与软件包锁。保留 owner-only、公开提交关闭、缓存豁免未部署，不创建付费服务。

ImageBuilder 50834093692 已核对真实 run 的 workflow path、分支及 commit 与 repack 验收门一致，仍在源码编译，尚无 Artifact；不提前提交 repack、不重复全量编译。

## ImageBuilder 导出成功

原任务 50834093692 已成功结束，独立导出 artifact 17463915612（125,444,383 字节），源固件离线检查通过。已实际触发独立重组验收 50860615238，重组结果尚未核对。不得以导出成功代替重组成功、真机或 OTA 验收。

首次重组 50860615238 已实际生成镜像且内核/manifest/运行文件/元数据检查通过；最终板级比较发现 247 个差异路径全部位于缺失的 usr/share/tyfza1/kmods 本地 APK 仓库，故任务失败且未发布镜像。修复 commit ad83f93fd317e783f704961b7e5e1539c949e83d 从同源已校验的 original-rootfs.squashfs 保留该目录，不放宽检查，不重新源码编译。重测 50861088502 已启动，结果待验收。真机、独立 FIT 签名真实性与 PassWall 运行尚未验收。

重组修复 50861088502 成功：40,192,314 字节 sysupgrade，550/550 板级文件一致。自选变体 50862220575 成功：仅去 tcpdump，39,905,594 字节，内核/请求 manifest/550 项板级文件一致。网站提供两种已验证的配置和管理员复制参数入口；正式用户提交、任意选包、真机及 OTA 发布仍关闭。

## 长期资源库验收完成

归档 50865815668：内部 Release 491634095 / asset 917208335，125444383 字节，SHA256 51b16c4620c673339e110e45cf00173974c8b941f58e9ce4d51966c8ca2896ac。8 个 GnuTLS 自检 PEM 与固定公开上游源码逐字节匹配，启发式扫描无剩余报警；嵌套包、二进制秘密和再分发权利未完成审查，不公开。只读草稿读取失败 50866125776 后，独立 fetch job contents:write 按数字 ID 读取，不执行归档内容；只读 repack job 从同一次 run 的 1 天传输 Artifact 再验 SHA。50867530188 完整成功，40,192,314 字节升级包，550/550 项板级路径一致。原 Artifact 到期不再阻塞，Release 仍可被管理员删除或修改，哈希不符则拒绝。用户请求锁已绑定 Release，测试待核对。正式用户提交与 OTA 仍关闭。

长期资源阶段收尾：50873452062 从同一长期 Release 完成 without-tcpdump 变体，39,905,594 字节，550/550 项关键路径一致。50872806306 的 54 项自动测试通过，确认旧 Artifact 到期后原型请求仍可受理；50873589173 已部署网页真实 Chromium 1280/360 双视口与两种参数复制测试通过，修复此前手机溢出。资源草稿保持非公开，嵌套包与再分发审核仍未完成；真机、正式用户提交、OTA 发布仍关闭。不再重复归档或重组验收。
