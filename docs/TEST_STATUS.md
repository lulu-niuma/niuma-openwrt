# 测试证据与验收范围

交接日期：2026-12-22（北京时间）。以下历史证据取自 docs/BUILD_PIPELINE.md 和此前开发记录；交接时直接重查 PR #2 最终功能回归 50880483490，GitHub 返回 completed / success。其他历史记录如需独立重验，先读取原 run，禁止为取证重复编译。

## 平台与后端

| 范围 | Run | 结果和限制 |
|---|---|---|
| 已部署静态站、真实 Chromium 1280/360 双视口 | [50873589173](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50873589173) | 通过，含两种参数复制与移动端溢出修复；不含真实登录 |
| 长期资源与请求规范化 | [50872806306](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50872806306) | 54 项自动测试通过；不代表真实 dispatch |
| WSGI 持久化登录与网页原回归 | [50877445755](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50877445755) | 成功；模拟 OAuth |
| 登录前端 | [50877699737](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50877699737) | 成功；模拟 DOM/HTTP |
| 用户额度查询 | [50879630826](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50879630826) | 成功；账号隔离、退款与北京日切 |
| 私有任务历史与前端 | [50880451250](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50880451250) | 成功；50 条上限、拒绝身份伪造、精确 run ID、退出清空 |
| PR #2 最终功能回归 | [50880483490](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50880483490) | 交接直接核对 success，head 6c4eca25e9764e4bc3ec9043307e2c926cdecfde；未合并 |
| OTA 校验 | [50843549029](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50843549029) | 11 项主机集成，sysupgrade -T 为测试替身；无真实刷机 |
| HTTPS 部署包（接手首轮） | [50892866990](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50892866990) | 成功；commit ad69157580b025db80fc8ef5f111df9334c51643，ubuntu-24.04 标准 Runner；含部署预检、/api/health、模板无秘密/加固测试。此前 05fe47f 的 run 50892466313 失败，原因是测试断言了未推送的 workflow 路径变更，已修正。未部署、未做真实 OAuth/HTTPS 端到端 |
| 管理员限定提交门禁（离线轮） | [50895745781](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50895745781) | 成功；commit 1d182951cbccd50a74d168eaaefa00a1213cc987，ubuntu-24.04 标准 Runner；总开关关闭一律 disabled、开启时 admin_only 拒绝普通用户/匿名、幂等回放原结果不重复调度、uncertain 不自动重试、调度未就绪不扣额度/不烧幂等键。模拟调度，未接真实凭据、未触发真实编译 |
| 任务状态/下载查询侧 + 离线就绪收敛（一次性直推 main） | [50903505359](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50903505359) | 单任务查询隔离（他人/不存在同 404、匿名 401）、四状态文案与产物过期提示、普通用户四门禁矩阵、门禁审计；全部离线模拟，未接真实凭据、未触发真实编译、提交保持关闭。交接复核 main ef8f4f5 的 CI success |
| 网页登录试点区块可见性 | [50897626531](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50897626531) | 成功；commit 23f5838dced435980698180d4c59945e7f7acbbd，ubuntu-24.04 标准 Runner；Pages 路径 /niuma-openwrt(/) 后端不可用时区块可见、文案为登录试点准备中且无登录按钮，后端可用场景不回归。后端仍未部署、编译提交未开放 |

## 固件、快速打包及资源

| 范围 | Run | 验收 |
|---|---|---|
| x86 基础/诊断及选包 | [50816924245](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50816924245) | 编译与离线验收；更多选包记录见 BUILD_PIPELINE |
| TYFZA1 定制源码构建 | [50819566336](https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50819566336) | 40,192,314 字节定制测试镜像 |
| TYFZA1 定制独立检查 | [50840821788](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50840821788) | 离线通过，不代表启动/PON/插件运行 |
| 专用 ImageBuilder 导出 | [50834093692](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50834093692) | 125,444,383 字节资源 |
| 首次重组 | [50860615238](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50860615238) | 失败：缺 247 项本地 APK 路径；已修复 |
| 修复重组 | [50861088502](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50861088502) | 成功，550/550 板级路径一致 |
| 去 tcpdump 变体 | [50862220575](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50862220575) | 成功，39,905,594 字节 |
| 长期归档及重组 | [50865815668](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50865815668)、[50867530188](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50867530188)、[50873452062](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50873452062) | 长期来源的两种重组均成功；550/550；内部草稿不公开 |

长期来源固定 ID 和 SHA256 见 BUILD_PIPELINE.md、prototype/build_request.py 与 repack 工作流。原临时 Artifact 过期不应导致重新全量编译；长期来源缺失/哈希不符必须拒绝并报告。草稿仍可被管理员变更或删除，不能称作绝对永久存储。

## 尚未验收（不得勾选完成）

- 正式 HTTPS 用户后端、实际 GitHub OAuth 登录及真实账号端到端。
- 独立调度凭据、真实管理员提交、不可变 x86 包源、真实运行状态核对、实际下载授权、真实缓存豁免。
- 普通用户开放与 VIP/收费（关闭）。
- 两种设备真机验收；x86 QEMU 内部 LuCI 已核验，但宿主 HTTP 转发曾返回 403；TYFZA1 独立 FIT 签名真实性、实际空间、PON/Wi-Fi/LAN、PassWall 运行与恢复仍待检查。
- OTA 正式集成、下载/UI、设备密钥部署、真实升级及回滚，stable 保持禁用。
- 内部资源的嵌套包、二进制秘密和再分发权利审查。

记录新测试时附 exact commit/run、执行环境、结果及未覆盖范围。只使用 GitHub 标准托管 Runner；不要用其他机器重复编译。

## 接回开发验证

- Muse 原 PR #4 50900805018 success；main ef8f4f5 的 50903505359 success，重叠任务查询文件一致。
- 现 PR #4 部署加固加入真实 HTTPS 代理 smoke，结果以当前 head 的 Actions 为准，未确认通过之前不标记验收完成。

- 部署加固实际联合验收：[50918659680](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50918659680) success，head 4afb2ec9a191a27642a4eabc2ab787fd0b58e61c；86 项 Python、两项 Node 回归、实际 TLS/Nginx/Gunicorn、代理用户 socket、静态白名单、认证及日志检查。此前失败是测试初始 CWD、控制 socket 和 Runner sudo run-as，已修复；未实际部署或执行真实 OAuth。
- 工作流锁校验新增测试以最新 PR #4 CI 为准，真实 tag/ruleset 尚未配置，不视为真实调度已通过。

- TYFZA1 锁校验及原回归：[50919726688](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50919726688) success，head 37451a6a91fe6d6869b864388843fcd88fe7f6dd；92 项 Python、两项 Node、HTTPS smoke。真实 ruleset/tag 仍未配置。新凭证/单次管理员接线的结果以本轮 CI 为准。

- 独立锁凭证/管理员接线：[50923173353](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50923173353) success，96 项 Python + Node + HTTPS + 实际 Linux 权限。
- 网页管理员入口：[50923859595](https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50923859595) success，97 项 Python + Node + HTTPS + 权限 smoke。
- 本轮只读历史资源核对：50867530188 / 50873452062 两个 job success，固件产物 17465693211 / 17470340318 元数据存在；后者 expires 2026-12-28T18:51:04Z，SHA256 ZIP digest d0e4223efba4ae4112a7842b4e5ab39beb200064ab12ce857848c0db44aacdaa。未下载或验字节，不能证明当前用户可下载；新结果查询回归以本轮 CI 为准。

## 宝塔 VPS 部署验证（2026-12-23）

- 部署对象 main 5755900，域名 op.tingfz.com（Cloudflare CDN）。源站 curl：HTTP 首页 200、HTTPS（证书校验）首页 200、/api/health 502（后端未启动，符合预期）；经 CDN 首页 200 且登录区块文案为准备中；经 CDN /api/health 403（Cloudflare Bot 挑战，未达源站）。
- 预检以服务账户运行：仅 missing OAuth Client ID/Secret 两项；gunicorn 27.0.1；nginx -t 通过；systemd 单元 disabled/inactive。未做真实登录验收，未触发编译。

## 2026-12-23 晚生产后端启动验证

- 环境：所有者宝塔 VPS，域名 op.tingfz.com（Cloudflare CDN Full Strict），main 5755900 部署代码。
- 预检 preflight-ok；systemd niuma-pilot enabled/active。
- 源站 curl：/api/health 200 {"status":"ok"}；/api/me 200 未登录态；首页 200。
- 经 CDN：首页 200；/api/health 与 /api/me 403 Cloudflare Bot 挑战（未达源站），待所有者加 /api/* 例外规则。
- 未覆盖：浏览器真实 GitHub 登录、刷新/退出/角色验收；编译提交关闭，未触发编译。
