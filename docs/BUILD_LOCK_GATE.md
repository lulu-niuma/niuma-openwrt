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
