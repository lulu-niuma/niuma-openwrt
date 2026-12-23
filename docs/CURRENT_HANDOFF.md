# 当前交接点 — 2026-12-22（北京时间）

接手：ChatGPT（所有者已要求从 Muse AI 接回）。只限本平台及配套固件仓库。Muse 停止施工，先读 AGENTS.md。

## 代码位置

- 平台： https://github.com/lulu-niuma/niuma-openwrt
- 公开静态站： https://lulu-niuma.github.io/niuma-openwrt/
- 开发分支：work/task-status-query-20261222
- 继续现有 PR： https://github.com/lulu-niuma/niuma-openwrt/pull/4（#2、#3 已合并）
- 交接前最后功能 commit：6c4eca25e9764e4bc3ec9043307e2c926cdecfde（24 次提交）；基线 main：40bb5a3f00e1759c0c5325e01931d72f199d66d6。该历史 PR 已合并；后续交接文档提交不等于功能变更。接手时核对实时 head，不回退到旧 SHA。
- 最终功能回归实际确认 success： https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50880483490
- 固件后端： https://github.com/lulu-niuma/niuma-ponwrt；main 在交接核对时为 7655bfe53c8e68815564b9eecadc30ee0f35d011（v0.9.5-beta），另有 work/tyfza1-passwall1-xray 分支。只读检查后再决定是否需要修改；未确认外部 submodule 的全部读取与再分发权利。

## 架构与实际完成范围

1. x86/64：官方 OpenWrt 25.12.6 ImageBuilder，基础/诊断/允许列表选包；校验 builder 与 manifest。真实不可变软件包源锁定仍需完成，不能仅填哈希占位启用调度。
2. TYFZA1：配套独立源码构建，已导出专用 ImageBuilder 并建立长期内部资源 Release。两种已验收快速重组变体（original、without-tcpdump）使用同一固定来源。只在真实变更需要时重新源码构建。
3. 网页：GitHub Pages 已在线，电脑与手机布局、设备插件选择、495 个 APK 目录、管理员手工触发参数及测试产物链接通过既有测试。静态站不运行后端。
4. 用户后端：prototype/pilot_app.py:create_app() 为 WSGI 工厂，GitHub OAuth、SQLite、同源 Cookie、每日额度及任务台账已在 PR #2 实现并自动测试。prototype/pilot-ui.js + index.html 提供登录、退出、剩余额度、最近 50 条自己的任务及已确认 run ID 链接。HTTPS 根路径和有效 API 才显示登录面板。GET /api/me、/api/quota、/api/builds 与 POST /api/logout 等已实现；POST /api/builds 在试点中保持禁用。
5. 调度：prototype/build_request.py、admission.py、build_service.py、dispatcher.py 已实现允许列表、设备隔离、原子额度、一次性认领、不确定结果保留与模拟调度。真实调度没有开启。任务台账的 submitted 仅表示已提交，不是编译成功；当前不是自动产物交付。
6. OTA：已有离线校验原型和 11 项主机集成测试，未内置正式固件，stable 不发布。真机启动、PON、Wi-Fi、LAN、升级与恢复尚待实际设备验收。

## 2026-12-22 接手轮次（Muse）

- 核实交接 head 为 7ca1431898345f1a6360dd9d395bfb93bfddc433，
  PR #2 无冲突，交接后 CI run 50886704405 为 success。
- 按 ROADMAP P0 完成无秘密 HTTPS 部署包：deploy/ 模板
  （Gunicorn 固定版本、systemd、nginx、env 模板）、
  prototype/deploy_preflight.py 预检、GET /api/health、
  prototype/test_deploy_package.py 自动测试。注：CI 路径加入
  deploy/** 需 workflows 权限，本轮未改 workflow 文件，待权限
  具备后补；本轮 prototype/** 变更仍会触发 PR CI。
- 本轮提交 ad69157580b025db80fc8ef5f111df9334c51643，
  CI run 50892866990 success（详见 TEST_STATUS.md）；未部署、未合并、
  未开启构建提交。下一步仍是所有者指定域名/承载/OAuth 后做真实
  登录试点验收。
- 离线轮（所有者选择先不指定域名）：补 P1 管理员限定提交门禁缺口。
  BuildService 新增 admin_only（默认 True）：总开关开启时普通用户仍
  denied、匿名 unauthenticated，总开关关闭一律 disabled；Dispatcher
  新增 ready() 并在预留前检查，未就绪（无凭据/非保护 tag）不扣额度、
  不烧幂等键；幂等重复请求回放原结果（submitted 带 run_id、
  uncertain 保持 uncertain 待核对），不重复调度/扣额；http 状态映射
  补 not-claimed/rejected/cache。新增 prototype/test_admin_gate.py。
  提交 1d182951cbccd50a74d168eaaefa00a1213cc987，CI run
  50895745781 success。生产配置仍 NIUMA_ENABLE_BUILDS=0、POST
  /api/builds 禁用，未接真实调度凭据、未触发真实编译。
- PR #2 已由所有者批准合并进 main，合并提交
  374046dcc79d15b1f7d67136dd9734609cd69c3e。
- 网页可见性轮（分支 work/pilot-panel-visible-20261222）：静态站
  登录试点区块默认可见，后端不可用时显示“登录试点准备中：后端
  尚未上线，编译提交未开放”且不提供登录按钮；pilot-ui.js 路径
  放宽到 / 与 /niuma-openwrt(/)，后端同源可用时行为不变。
  提交 23f5838dced435980698180d4c59945e7f7acbbd，PR #3，
  CI run 50897626531 success（见 TEST_STATUS.md）。
- 任务状态与下载闭环查询侧离线轮（分支
  work/task-status-query-20261222）：新增 GET /api/builds/{request_id}
  单任务查询（仅本人；他人 id 与不存在 id 同为 404 不泄露存在性，
  匿名 401，非法 id/query 400）；台账行统一输出 state_label
  （reserved 已预留·尚未提交 / uncertain 提交结果待核实 /
  rejected 未提交 / submitted 已提交·待查实际编译结果，不称编译
  成功）、run_url、download_state、download_note（产物限期保存、
  过期或未生成时运行页面无下载，不保证可用，不伪造下载链接）；
  列表与单查同构，前端严格校验新字段并显示过期提示。新增
  prototype/test_task_status_query.py。全部离线模拟，未接真实
  凭据、未触发真实编译，POST /api/builds 与 NIUMA_ENABLE_BUILDS=0
  保持关闭；真实 run 状态（运行中/完成/失败）与产物有效期核对
  仍待真实调度试点。CI 证据见 TEST_STATUS.md（本轮补记）。

- 同批离线收敛（所有者要求一次性写入）：新增
  prototype/offline_readiness.py 机器可读门禁审计（owner-only/
  匿名/普通提交/VIP 关闭、每天 2 次、北京时区、免费标准 Runner、
  OTA stable 空/禁用；launch_ready 恒 false 并列真实世界阻塞项）、
  普通用户开放四门禁矩阵与模拟额度/幂等回归
  （prototype/test_offline_readiness.py）、docs/OFFLINE_READINESS.md
  验收清单。软件包锁仅格式校验，不等于真实锁已核实。本批直推
  main 一个提交，CI 结果见该提交的 check run（见 TEST_STATUS.md）。
  真实登录、真实调度、普通用户开放、真机、OTA 正式集成仍未做。


## ChatGPT 接回轮次

- Muse 停工后核实 PR #4 head 4b1a08493a49a8264f9cfb18e066172cf6495a0d，CI 50900805018 success；PR #2/#3 已合并，固件仓库未变。
- 继续原 PR #4：独立静态发布白名单、明确 socket 代理组、日志脱敏、部署目录触发 CI、真实临时 TLS/Nginx/Gunicorn 联合 smoke。生产未部署，测试以新 head 的实际 Actions 结果为准。
- 检查发现 main 已有 Muse 直推的 ef8f4f57de33dea7f1ffdcb0bf1561b5b33de622，CI 50903505359 success；任务查询的 8 项重叠源码逐文件 blob SHA 一致。仅在 PR #4 工作分支合并主分支历史，保留其离线门禁与测试，未写 main。
- 不开启调度、不改固件、不合并到 main。下一步核实不可变 ref 与软件包锁并补真实业务验收，仍须所有者提供获授权的 HTTPS/OAuth 环境。

## 部署验收与第一条受控调度路线

- 真实临时 HTTPS 联合验收 50918659680 success；代码 4afb2ec9a191a27642a4eabc2ab787fd0b58e61c。无需重复修复该阶段；保留实际生产域名、OAuth、systemd 验收。
- 管理端只读重查长期资源 491634095 / 917208335：仍为 draft/prerelease、125444383 字节，digest 与既有 SHA256 一致。不是重新下载验字节，更不是授权公开。
- 首选 TYFZA1 已固定资源的两种变体接通管理员试点。新增 prototype/build_lock.py 读取精确 tag、仓库本地 active ruleset（禁止更新/删除、明确无绕过、精确匹配）、批准 commit 上的 workflow 和草稿资源元数据；缺失或不一致即拒绝。部署端尚无真实可信验证边界，禁止给网页主进程管理员 Token。真实 x86 路由保持关闭，直到实际不可变包源完成。
- 调度请求明确要求返回 run ID；受控 TYFZA1 工作流在读取草稿资源之前核对 GITHUB_REF/GITHUB_SHA 与服务端批准的 revision。保留既有管理员手动路径，不重新编译。新 CI 待核对；未创建实际 tag、ruleset 或凭据，不开启总开关。

## 独立锁凭证及单次管理员试点接线

- 上轮 37451a6 的 CI 50919726688 success（92 项 Python、Node 与真实 HTTPS 联合验收）。
- 新增 root 独立管理端刷新脚本 deploy/refresh_build_lock.py 与 prototype/lock_attestation.py：从 GitHub 只读核实元数据后原子写入严格绑定的 120 秒短时凭证，过期、缺失、非 root 所有或可被非 root 写入时关闭。网页进程不持有管理员校验 Token。
- 新增独立 admin_pilot:create_admin_app() 接线，仅允许已批准的 GitHub 数字管理员身份、单一 request ID、TYFZA1 固定变体，重复由既有原子台账拦截。原生产登录试点 factory/unit 完全保持关闭，真实切换需所有者批准；x86 仍不开放。
- 新测试待本轮 CI 核实。没有创建真实标签、保护规则、凭据或部署，没有执行固件构建。

## 管理员网页入口（本轮）

- 上轮 b1f668b / 50923173353 success，96 项 Python、Node、HTTPS 与真实 Linux root/服务 UID 凭证隔离通过。
- 在原账号区新增 TYFZA1 固定管理员单次提交区，仅同源根路径且 GET /api/admin-trial 证实身份和配置后显示。未授权管理员/普通用户不获 offer，匿名拒绝；锁失效/请求已存在禁止新提交。浏览器只发服务器指定的固定 payload 和 request ID，不持有 GitHub 凭据；未知结果不自动重试。原登录-only 工厂没有 offer，Pages 保持诚实关闭。新测试以当前 head CI 为准。
- 尚未配置真实域名/OAuth/保护 tag/调度 Token，未合并、部署或触发固件构建。下一步真实 run 与产物核对，仍以已授权的单次试点为验收门。

## TYFZA1 真实运行与固件产物查询

- 上轮 7b87aff / 50923859595 success，97 项 Python、Node、HTTPS 与权限 smoke。
- 实际只读核实旧 run 50867530188 和 50873452062 的两项作业成功及对应测试固件 Artifact；后者为 workflow_dispatch / repack-tyfza1.yml / f3c3ba5cd9d72df974cf0179a3746332c539733e / attempt 1，固件 Artifact 17470340318、79800252 字节、expires 2026-12-28T18:51:04Z。未重新下载或验 ZIP 字节。
- 新增仅指定管理员 GET /api/admin-trial/result，按持久台账 fingerprint 及固定身份/ID 查询已确认 run，核对仓库 ID、workflow ID/path、事件、commit、tag、attempt，再确认成功 run 的唯一指定测试固件 Artifact、digest 元数据及有效期；仅提供 GitHub 账号权限约束的固件下载链接，不代理 ZIP、不暴露 Token、不自动轮询或调度。网页手动查询，其他账户或未确认任务不请求 GitHub；已过期/未知/错误不提供下载。新 CI 待核实。
- 注意既有公开仓库工作流使用 locked-resource-transfer 临时 Artifact。草稿 Release 本身私有并不保证临时 Actions Artifact 私有；在任何新真实试点之前须完成内部资源保密/再分发审查，必要时更换隔离传输方式，不提供内部资源下载、不删除历史记录。实际正式域名/OAuth/tag/调度授权仍未落实。

## 内部资源中转隔离（本轮）

- 上轮 da45715 / 50925083497 success，102 项 Python + 网页 + HTTPS/权限 smoke。
- 保留原两个 Runner 作业和固定资源 SHA256，改为 GPG AES256 加密传输，公开仓库只上传密文；接收作业重新核对原始 SHA256、内部清单和来源。没有有效的所有者密钥时，在访问草稿前失败。
- 新增测试直接执行工作流加解密步骤，验证虚构资源往返、缺失/错误密钥、篡改拒绝与上传路径；以本轮 CI 为准。
- 未配置真实密钥、未重新编译、未合并。历史明文中转 Artifact 的风险仍存在；需所有者明确批准清理（不删除运行记录/固件输出），并完成资源与最终输出/日志公开审计、收敛可运行含 secret 工作流的写入权限。不能声称仅加密即完成生产保密验收。下一步按现有上线门禁办理，避免无限增加离线功能。

## 上线前权限收敛

- 上轮最终 head 12e60a2 / CI 50925990274 success。管理端只读核实当前尚无 tyfza1-owner-build Environment、无同名 repository transfer secret；原 Muse 6907699 仍有 Write。
- 新工作流的两个资源作业均引用专用 Environment，强制已批准 tag/commit（拒绝 main 旧路径）；操作员 lock 验证必须核对单一所有者 reviewer 及唯一精确 tag 类型策略。未实际配置，未合并。真实权限范围以 GitHub 设置与实际 API 为准。
- 历史仍存 2 个明文中转 Artifact（仅这两份，不删除正常固件/报告），未过期时有潜在公开访问风险；具体清理清单见 OWNER_LAUNCH_CHECKLIST.md。未下载内部资源、不删除或更改任何权限。
- 当前应停止新增无关离线功能，按所有者批准顺序收尾 P0 上线、资源审核及一次真实 TYFZA1 编译，之后再完成 x86 不可变源与普通用户开放。

## 当前卡点

- 正式同源 HTTPS 运行环境、受支持的生产 WSGI 服务、OAuth 应用及真实用户登录尚未配置/验收。先做部署包和配置检查，不自作主张购机或操作现有服务器。
- PR #2 已合并（374046d）；后续变更走新分支 PR，合并仍需所有者批准（本轮网页可见性 PR 已获批准）。
- 真实调度需独立最小权限凭据、保护且核实不可变 ref、真实软件包锁、运行结果核对、缓存与产物授权。普通用户和 VIP 提交关闭。
- Muse 连接器曾报告没有列 Actions 运行历史的工具。优先使用 PR check 或现有 run 链接，无法读取日志就报告缺口，请所有者提供证据；不得冒称已通过或为了查日志重新编译。
- 长期资源为内部草稿，嵌套内容、二进制秘密扫描和再分发权利仍未完全审查；不得公开资源草稿或签名材料。

## 下一步

按 docs/ROADMAP.md 执行。每轮先读最新 head 和本文件，完成后更新本文件的最新提交、实际测试、剩余事项与唯一写入者。原有 docs/BUILD_PIPELINE.md 是历史记录，后面的验收条目覆盖前面的旧状态；不要把早期“编译中”当作当前未完成事项。

禁止重复已有阶段，禁止在公开文档写入真实凭据或无关仓库的信息。

## 宝塔 VPS 部署（2026-12-23）

- 所有者指定域名 op.tingfz.com（Cloudflare CDN 代理，Full Strict），承载为所有者宝塔 VPS（Debian 13）。已部署 main 5755900：宝塔 nginx vhost 同源静态站（index.html、prototype/pilot-ui.js、catalog/*.json 白名单）、/opt/niuma-openwrt 代码、专用账户 niuma-pilot、venv gunicorn 27.0.1、systemd 单元已安装未启用未启动、/etc/niuma-pilot/pilot.env 已写 NIUMA_ORIGIN/NIUMA_ADMIN_IDS/NIUMA_STATE_DIR/NIUMA_ENABLE_BUILDS=0。
- 源站 Let's Encrypt 证书已签发（acme.sh webroot，至 2027-03-23，自动续期 reload nginx）。源站 HTTPS 首页 200、经 CDN 首页 200，登录区块诚实显示准备中。
- OAuth 应用尚未创建：预检仅报 missing:NIUMA_OAUTH_CLIENT_ID 与 missing:NIUMA_OAUTH_CLIENT_SECRET，后端保持未启动，/api/health 源站 502；经 CDN 的 /api/* 请求被 Cloudflare Bot 挑战拦截（403 cf-mitigated: challenge），需所有者在 Cloudflare 面板为 /api/* 设置不缓存且跳过 Bot 挑战/透传 Cookie。
- 下一步：所有者创建 GitHub OAuth App（回调 https://op.tingfz.com/api/login/callback），经安全渠道填入 Client ID/Secret 后预检通过再启动服务做真实登录验收；编译提交保持关闭。

## 2026-12-23 晚 OAuth 配置与后端启动

- 所有者已创建 GitHub OAuth App（回调 https://op.tingfz.com/api/login/callback），Client ID/Secret 已填入服务器 /etc/niuma-pilot/pilot.env（root:niuma-pilot 0640，不进仓库）。
- 预检 preflight-ok；niuma-pilot 服务已 enable 并 active。启动时修复两处部署问题：单元 Group=niuma-pilot-proxy 组不存在（已建组并将 www、niuma-pilot 加入），代码目录组权限与服务主组不一致（已加 SupplementaryGroups=niuma-pilot drop-in）。
- 源站验证（--resolve 到 127.0.0.1）：/api/health 返回 {"status":"ok"}，/api/me 未登录返回 {"authenticated":false,"role":null}，首页 200。编译提交保持关闭（NIUMA_ENABLE_BUILDS=0），未触发编译。
- 经 Cloudflare CDN：首页 200；/api/* 仍被 Bot 挑战拦截（403 Just a moment，未达源站），需所有者在 Cloudflare 面板为 /api/* 设置不缓存、跳过 Bot 挑战、透传 Cookie 后，再做浏览器真实登录验收（登录、刷新、退出、角色）。

## 网页重设计（2026-12-23 晚，所有者要求）

- index.html 重设计为清爽浅色、手机优先：顶部导航栏（站名+状态徽章）、Hero、醒目登录卡片、x86/TYFZA1 双设备卡片（选包改可点选卡片网格，勾选/复制逻辑不变）、495 包目录搜索、编译规则卡片网格、最近记录列表行、页脚仓库链接。CSS 内联、系统字体、无外部 CDN 资源，部署白名单不变（无新增文件）。
- 功能契约不变：pilot-account 等全部 id、pilot-ui.js 行为、选包与快速打包参数、目录搜索、状态刷新均保留；本地 node prototype/test_pilot_ui.cjs 与 test_platform.cjs 通过。
- 诚实文案更新：后端已上线，登录接口被 CDN 挡时显示“登录接口暂不可用：后端已上线，登录待 CDN 规则放行；编译提交未开放”（pilot-ui.js 与测试同步），不再写“后端尚未上线”。
- 编译提交保持关闭；Cloudflare /api/* 规则仍待所有者设置，之后做浏览器真实登录验收。

## 网页深色主题与导航升级（2026-12-23 深夜，所有者要求）

- 所有者看过浅色版后要求再好看一档、含菜单与整站主题风格。index.html 升级为完整设计系统：CSS 变量统一主题色/圆角/间距/阴影，深色默认（深空蓝黑、玻璃拟态卡片、青绿电蓝渐变、Hero 网格光晕与渐变大标题、状态徽章发光点），浅色主题可切换（菜单内按钮、内联 SVG 图标、localStorage 记忆、head 内联脚本预设 data-theme 防闪烁）。
- 导航菜单升级：logo 标记+设备/选包/软件包目录/编译规则/最近记录/仓库锚点、hover 下划线与胶囊高亮、粘性毛玻璃顶栏、当前区块高亮、登录入口右侧常驻（锚点到登录卡，不造假状态）；手机端汉堡按钮展开下拉面板。
- 契约不变：全部 id/链接/参数/pilot-ui.js 行为保留，诚实文案不变（后端已上线、编译提交未开放）；本地 test_pilot_ui.cjs 与 test_platform.cjs 通过（后者同步脚本选取与导航/主题断言）。
- 登录已由所有者浏览器验收：可登录且显示管理员；Cloudflare Bot Fight 保持开，Page Rule 已加 op.tingfz.com/api/* 缓存绕过。编译提交保持关闭，下一步管理员真编译待所有者改天推进（调度凭据+软件包锁）。

## 网页默认浅色（2026-12-23 深夜，所有者要求）

- 无 localStorage 偏好时默认浅色：html data-theme 默认 light、head 预设脚本默认 light、CSS :root 为浅色变量（深色改为 data-theme="dark" 覆盖），浅色变量微调背景/卡片/导航质感；手动切换后仍以 localStorage 记忆，已选过深色的浏览器保持深色直至点切换。
- 契约与诚实文案不变，编译提交保持关闭。

## 分类定制结构（2026-12-24，所有者要求）

- 所有者确认参考站为 https://openwrt.ai/（Kwrt 在线定制编译），要求照其
  流程搞自己的、分成 x86/64 软路由与光猫两个分类，以后可加分类。
- index.html 重组为数据驱动：`CATEGORIES` 配置数组渲染分类 Tab 与每分类
  六步面板（选设备带型号搜索、常用包点选、自定义包名校验、代理插件
  单选、系统设置、配置摘要可复制）；x86 用允许列表包集+ EFI/Legacy+
  Overlay，光猫用 495 目录搜索勾选+默认 PassWall2+PON 不可猜提示+
  快速打包区保留。菜单加分类入口。新增分类方法见 docs/CATEGORIES.md。
- 登录/管理员/默认浅色主题切换/目录/规则/记录/仓库保留，旧 id 保留；
  编译按钮诚实禁用（编译提交未开放，管理员真编译待调度凭据），
  NIUMA_ENABLE_BUILDS=0 与 POST /api/builds 禁用不变，未触发真编译。

## 站点规划与安全/性能（2026-12-24，所有者追加要求）

- 所有者要求：规划好、好看、占用低、流畅、无安全风险、防 AI 扫抄。
  规划见 docs/SITE_PLAN.md；index.html 约 44KB（gzip 约 15KB），
  无外部资源，495 包搜索+上限 60 条渲染，后端单 worker 不变。
- robots.txt 禁 AI 爬虫（GPTBot/ClaudeBot/CCBot 等）+ meta noai；
  前端零秘密、核心逻辑在后端，不做代码混淆充数（外观可仿，
  壁垒在后端编译/额度/数据，已如实说明）。
- nginx（仅 op.tingfz.com，改前备份、nginx -t 后 reload）：CSP 内联
  脚本 sha256 hash 白名单、nosniff、X-Frame-Options DENY、
  Referrer-Policy no-referrer、HTML no-cache、/api/login 与 /api/
  limit_req、敏感路径 404。改内联脚本后须重算 CSP hash。
- 简化重设计轮（2026-12-24，所有者反馈类别太多、要简单、自己设计）：
  页面收成一条主线：细导航（定制/记录/仓库/主题/登录）→ 标题 → 登录 →
  两张分类大卡（x86/光猫，CATEGORIES 配置驱动保留）→ 定制区三块
  （插件合并一块、更多设置折叠、底部粘性摘要条）。
  砍掉六步编号、独立 495 目录区（并入光猫包搜索）、规则大区块与
  Hero 标签；记录/规则折叠小列表。index.html 43.6KB → 约 26.5KB。
  SITE_PLAN.md 改一页纸简化版。编译仍关闭，登录/主题/安全头保留；
  内联脚本变更后 CSP hash 已重算更新 nginx。

## 宝塔面板注册（2026-12-24）

- 部署时直接写了宝塔 nginx vhost、未在面板数据库注册，故面板
  网站列表为空。已备份（/www/backup/niuma-panel-register-20261224001646，
  含 vhost、site.db、default.db、站点文件清单）后，把
  op.tingfz.com 注册进面板 site.db 的 sites+domain 表：
  project_type=PHP（纯静态，与现有 vhost 文件名惯例一致，面板可完整
  管理根目录/SSL/日志；用户在面板 网站→PHP项目 查看），
  path=/www/wwwroot/op.tingfz.com，status=1，备注“牛马 OpenWrt
  在线编译站”；补空 rewrite 文件。现有 vhost 未改动：HTTPS 证书
  （至 2027-03-23）、安全头/CSP hash、/api 反代+限流、静态文件、
  后端 systemd 全部保留，nginx -t+reload 后首页 200、/api/health ok。
- 注意：以后在面板里改该站 SSL/配置时，面板可能重写 vhost，
  改完须核对安全头/CSP/限流/反代是否还在。

## 2026-12-24 官方插件目录轮
- 按所有者要求不抄 openwrt.ai 插件大全：x86 插件改用 OpenWrt 官方 25.12.6
  x86_64 索引（luci/packages/base/routing/telephony + target）生成
  `catalog/official-plugins.json`（130 个、9 组，脚本 `tools/fetch_official_plugins.py`，
  来源见 `docs/PLUGINS.md`）；页面分组点选+搜索（上限渲染 80），中文名+包名+来源+状态，
  原允许列表 5 个标已验证、其余待验证；代理类标注第三方源单选；主题改为官方 5 个
  luci-theme（原 Argon/Aurora/Glass 非官方已去掉）；光猫仍用 495 包目录。
  编译保持关闭，未触发真编译。


## 2026-12-24 紧急修复（CDN 拦截子资源）
- 根因：Cloudflare Bot 挑战拦截外部脚本 prototype/pilot-ui.js 与 catalog JSON fetch（源站日志无子资源请求），登录卡无限“正在确认”、官方插件目录不显示。上一轮只验源站 curl 属漏检。
- 修复：pilot-ui.js、官方插件目录、光猫 495 包名全部内联进 index.html（66KB，gzip 约 20KB）；/api/* 请求加 8 秒超时兜底，失败显示明确重试文案。以后改 pilot-ui.js 须同步 index.html 内联副本并重算 CSP hash。
- 验证：jsdom 浏览器级 DOM 测试，api 正常时显示管理员、插件 130 个渲染 80 条；api 被拦时登录卡显示失败文案、插件仍渲染。

## 2026-12-24 登录门主页轮
- 所有者要求：做主页，登录进去才能看到定制/插件内容；主页要有主题/动画并介绍网站，后追加要酷炫。
- 结构：`index.html` 改为登录门主页（默认深色科技感：网格+光晕+轻量粒子 Canvas（节流/不可见暂停/reduced-motion 关闭）、玻璃拟态卖点卡、发光登录按钮、主题切换；中性介绍文案+选设备/挑插件/云端编译三卡）。未登录只见主页，源码无定制内容与代理插件名单。
- 定制页移至 `prototype/app.html`（原简化版，默认浅色+可切换），由后端 `GET /api/app` 登录后下发（未登录 401、无内容；CSP hash 后端运行时计算）。主页确认已登录后跳转 /api/app；退出/会话失效回主页。官方插件/光猫目录随定制页一并登录后下发；站点根 catalog/、prototype/ 静态文件已移除并在 nginx 封堵。
- 改 pilot-ui.js 须同步 prototype/app.html 内联副本；改任一页面内联脚本须重算 nginx 两处 CSP hash（主页+定制页全部脚本）。
- 编译保持关闭，未触发真编译。
