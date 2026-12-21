# 第一条真实构建路线：TYFZA1 受控锁

已有独立长期资源及两种重组验收，优先 TYFZA1；x86 的官方 ImageBuilder 本体虽有 SHA256，远端 APK 源仍可变，真实调度保持关闭。不要用占位哈希打开它。

1. 所有者批准 PR、选择已审核的实际 workflow commit 后，创建专用轻量 tag `refs/tags/niuma-build-...`。保护该精确 tag 的仓库级 active ruleset 必须禁止 update/delete、无 bypass。其他 tag/main 不受本设计影响。未经过批准不创建保护规则、不改现有 release。
2. 由独立可信管理端调用 `check_tyfza1_lock` 读取 GitHub 元数据。GitHub 只向具备规则写权限的读取者返回 bypass_actors；缺字段即拒绝，不能把管理员凭据配置到网页或调度进程。必须先落实独立验证边界（当前尚未部署），再开启真实 dispatcher。
3. 只允许获授权的服务端固定配置：ref、workflow commit、现有 TYFZA1 资源 SHA256。核验 tag 指向批准 commit、规则有效、workflow 存在、草稿资源元数据匹配。规则管理者仍能修改规则；管理变更必须暂停试点并复核，不承诺绝对不可变。
4. 真实 dispatch 在预留前、提交前验证；若证据消失则关闭。提交时传 expected_workflow_commit，workflow 在读取资源前检查 tag 和 GITHUB_SHA；仍由既有隔离 fetch job 验证原始 zip 字节，重组 job 再验。请求明确 return_run_details=true，未知结果不重发。仅模拟测试可使用替身 transport 和验证器。
5. 真实 OAuth、独立最小权限 Actions:write 凭据、可信验证边界及管理员单次试点授权缺一不可。生产 WSGI 仍拒绝 NIUMA_ENABLE_BUILDS=1；不会提前开放。只有 owner 批准后执行一次真实任务。

官方接口参考：
https://docs.github.com/en/rest/repos/rules
https://docs.github.com/en/rest/actions/workflows

## 独立操作员凭证及单次试点实现

- 获批准后，由 root 在正式承载机预建 /var/lib/niuma-build-lock（root:root 0755；所有父路径不得由普通用户写入、不得是符号链接）。操作员通过安全通道临时注入仅限本仓库的 NIUMA_LOCK_METADATA_TOKEN，执行 deploy/refresh_build_lock.py --ref <approved-ref> --commit <approved-sha> --ruleset-id <id>。不把 Token 放入命令参数、仓库、网站 env 或日志。脚本只 GET，先撤销旧凭证，成功后原子生成 root:root 0644 文件，120 秒自校验开始计时；失败即无凭证。文件只含公开绑定信息，不含秘密。手动删除文件立即关闭后续调度；不保证取消已经提交的任务。
- admin_pilot:create_admin_app() 为独立待验收入口，当前 systemd 仍运行 pilot_app:create_app()。不得只改 NIUMA_ENABLE_BUILDS 就上线。正式登录验收且 owner 批准单次试点后才受控切换，配置独立 NIUMA_DISPATCH_TOKEN（Actions 写权限，非管理端 Token）、NIUMA_ENABLE_BUILDS=1、NIUMA_ADMIN_TRIAL=1、NIUMA_BUILD_REF、NIUMA_BUILD_COMMIT、NIUMA_BUILD_RULESET_ID、NIUMA_TRIAL_ADMIN_ID（既有白名单之一）、NIUMA_TRIAL_REQUEST_ID 和 NIUMA_TRIAL_VARIANT。同一个固定身份及 ID 共享既有持久台账；不可清库或更换 ID 自动重试。试点通过后恢复登录专用入口；正式管理员不限额是后续阶段，不是本次授权。现有网页没有真实提交按钮，不把未上线功能展示为可用。
- 凭证是短时本地受信任快照，不是实时 GitHub 规则订阅。规则修改可能在 120 秒窗内尚未反映；任何管理变更必须先停试点/撤销凭证，工作流仍检查批准 commit。当前不自动刷新、不创建定时任务、不持久化管理员令牌。真实元数据校验和单次调度仍待正式环境验收。

- 管理端脚本及其 import 的部署代码必须由 root 拥有且不可被网页用户/普通用户改写；仅执行经所有者审核的固定版本，不以 root 运行可变 checkout。临时 GitHub Runner 的 ci-lock-smoke.py 使用虚构 metadata 测试 root 与实际服务 UID 间的文件边界，不使用真实 Token。

## 网页提交入口

同源 GET /api/admin-trial 仅返回获批准管理员的固定 request_id、device、variant、available、state；无管理/调度 Token，无其他账号数据。登录专用工厂及其他用户返回 404，匿名 401。网页仅在根路径且 offer 合法时显示试点区域，提交按钮仅在 available=true 且 unused 时启用。实际 POST /api/builds 仍由原服务验证精确 Origin、会话、固定身份/ID/变体和当前锁。按键立即禁用，失败或结果未知只读历史，不自动重发。已提交显示为待查真实编译结果，不冒称编译完成或可下载。登录专用工厂和 systemd 仍不切换；禁止把测试通过当作实际授权。

## 真实结果与下载查询

指定管理员手动 GET /api/admin-trial/result；身份与配置固定，服务按已确认 fingerprint/run ID 查询，拒绝任意 run ID 参数。仅接受同仓库、指定 workflow、workflow_dispatch、批准 commit/tag、首次 attempt；状态未核实、失败或运行中不提供下载。成功时只检查唯一 tyfza1-repacked-test-only 的来源、大小、SHA256 digest 元数据和未过期时间，生成 GitHub 固件 Artifact 链接。GitHub 仍负责下载登录/授权；没有独立下载字节哈希校验、缓存豁免或真机验收。默认公共只读查询，若遇 API 限制可另配独立、最小 Actions:read 的 NIUMA_STATUS_TOKEN，不复用调度/管理员/OAuth 密钥。查询不依赖当前短时提交锁，但仍需要试点服务存活。禁止自动重试构建。

**真实试点阻塞项：** 既有 repack 工作流把内部 draft 资源经 locked-resource-transfer Artifact 中转；在公开仓库中 Actions Artifact 可能被已登录用户下载。页面不展示它并不构成保密。新真实运行前必须完成资源内容/许可/秘密审计或使用受控隔离传输；不擅自删除既有证据或公开草稿。此前测试固件包仍是 test-only，不可宣称可安全刷机。
