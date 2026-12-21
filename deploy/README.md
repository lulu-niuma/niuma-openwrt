# HTTPS 登录试点部署包（无秘密模板）

本目录只提供模板和预检，不包含真实域名、OAuth 凭据或服务器信息，
也不代表已部署。生产部署须经所有者批准，并由所有者指定已授权域名
与承载环境后，按 docs/OWNER_PILOT_DEPLOYMENT.md 的验收顺序执行。

## 组成

- `requirements.txt`：固定版本 Gunicorn（生产 WSGI 服务）。
- `pilot.env.example`：环境变量模板，真实值只放服务器
  `/etc/niuma-pilot/pilot.env`（root:root，0600，由 systemd 读取），不进仓库。
- `niuma-pilot.service`：systemd 单元。专用非 root 账户、单 worker、
  Unix socket、专用代理组、启动前预检、文件系统加固；构建提交保持禁用。
- `nginx-pilot.conf.example`：同源 HTTPS 反向代理模板。静态站与
  `/api/` 同源；访问日志不记录查询字符串，Gunicorn 访问日志关闭，错误日志降噪；上线需复验实际日志。
- `prototype/deploy_preflight.py`：无秘密预检。只输出错误代码，
  不打印任何配置值，不创建数据库，不联系外部服务。

## 部署顺序（所有者批准后）

1. 在承载机建专用账户 `niuma-pilot` 和独立组 `niuma-pilot-proxy`，代码放 `/opt/niuma-openwrt`，
   用 `deploy/requirements.txt` 建 `.venv`（固定版本）。将实际 Nginx worker 用户加入该代理组并完整重启 worker，确认 socket 可访问、状态目录不可访问。环境文件由 root 拥有且 0600；代理组不授予密钥读取权限。
   由所有者在受控父目录下执行 `python3 deploy/stage_public.py /srv/niuma-pilot/www`（必须是新目录），仅发布七项静态资产，禁止以仓库根作为 web root。升级时创建新目录后受控切换、保留回滚版本；不覆盖旧根。
2. 预建状态目录 `/var/lib/niuma-pilot/state`（属主服务账户，0700）。
3. 按模板写 `/etc/niuma-pilot/pilot.env`，OAuth 回调固定为
   `NIUMA_ORIGIN` + `/api/login/callback`；`NIUMA_ENABLE_BUILDS=0`。
4. systemd 的 ExecStartPre 以服务账户接收 EnvironmentFile 并运行预检；必须通过。不要用 shell 命令打印或传递真实秘密。
5. 安装 systemd 单元与 nginx 配置（换成已授权域名与证书），
   先 `nginx -t`，再启动服务；检查错误日志及 OAuth 回调查询参数不落盘，若异常立即停用试点。
6. 健康检查：`curl -fsS https://<已授权域名>/api/health`
   应返回 `{"status":"ok"}`；该接口不返回账号、额度或任务信息。
7. 真实登录验收（登录、刷新、重启、退出、角色、跨账号隔离）
   按 docs/OWNER_PILOT_DEPLOYMENT.md 执行，构建提交保持禁用。

## 回滚

停止 `niuma-pilot` 服务、撤销 nginx 的 `/api/` 路由与测试 OAuth
凭据即可下线试点；状态数据库按敏感数据保留审计，不直接删除。
静态站、管理员手工 Actions 与长期资源不受影响。

## CI 验收

`deploy/ci-smoke.sh` 仅在 GitHub 托管 Linux Runner 上执行，使用临时自签 TLS、虚构 OAuth 值、独立服务用户和代理组验证真实 WSGI/Nginx 通路。不会进行真实 OAuth、外部调度或编译。实际 systemd 与正式域名、证书、账户、日志及回滚仍须在经授权的承载环境验收。
