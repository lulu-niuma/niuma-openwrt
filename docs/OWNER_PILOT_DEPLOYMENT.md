# 用户后端第一阶段：登录试点

本阶段提供 `prototype/pilot_app.py:create_app()` WSGI 工厂，连接实际 GitHub OAuth 适配器、SQLite 持久化数据库、HTTP API 与默认禁用的构建服务。不是已部署的服务。

## 部署条件

- 使用已获授权的 HTTPS 站点；生产静态网页与 /api 同源。GitHub Pages 本身不能运行 WSGI 后端。
- OAuth 应用回调固定为 HTTPS 站点根地址 + /api/login/callback。
- 服务进程使用非 root 专用账户，预建绝对路径状态目录（属主为服务账户，权限 0700）。数据库权限 0600；备份按同等敏感性保护。
- 由服务管理器注入 N I U M A 环境变量（下列名称去掉说明中的空格），不提交真实凭据、不开调试日志、不记录 OAuth 回调查询字符串。
- 环境变量：NIUMA_ORIGIN、NIUMA_OAUTH_CLIENT_ID、NIUMA_OAUTH_CLIENT_SECRET、NIUMA_ADMIN_IDS（逗号分隔的已核实 GitHub 数字 ID）、NIUMA_STATE_DIR。NIUMA_ENABLE_BUILDS 必须缺省或等于 0。
- 采用受支持的生产 WSGI 服务器，从 prototype 目录加载 pilot_app:create_app()；单进程首次初始化，确认数据库权限后再扩展 worker。服务只绑定 loopback 或 Unix socket，HTTPS 代理保留精确 Host，代理只允许受控站点访问 API。生产依赖版本、服务账户和域名尚未确定，不提供未经验证的一键部署命令。
- 本阶段不需要 GitHub Actions 调度 Token，不创建付费资源、不调用真实编译。

## 验收顺序

1. 自动测试：缺配置拒绝启动、数据库权限、登录状态持久化、会话撤销、构建提交返回 503。
2. 配置真实 OAuth 应用后，进行受控 HTTPS 登录及刷新、重启、退出验收；仅使用获授权测试账号。
3. 接前端登录状态；普通用户提交仍保持关闭，额度每日两次的规则不变。
4. 核实不可变工作流 ref、软件包锁、独立最小权限调度凭据后，再设计管理员限定提交；不自动开放普通用户或 VIP。
5. 真实 TYFZA1 启动、光口、联网和 OTA 验收另行保留，禁止以试点登录测试代替真机验收。

回滚：停止试点进程、撤销测试 OAuth 凭据和代理 API 路由，保留受保护的数据库用于审计。原有静态网页、管理员手工 Actions、长期资源 Release 保持不变。

## 额度只读接口

`GET /api/quota` 仅接受有效会话，按服务端已核实的 GitHub 数字身份查询 SQLite 记录，不接受客户端传入身份、日期或角色。北京时间每日重置；已预留及不确定任务计数，明确拒绝任务不计数。普通用户上限 2 次、管理员不限额。`submission_enabled` 单独反映提交开关，额度可读不代表能够提交。网页只有在同源 HTTPS API 返回有效状态时显示账号面板。生产部署仍需 HTTPS 域名及 OAuth 配置。

## 我的编译记录

`GET /api/builds` 仅查询当前有效会话对应的最近 50 条请求，`GET /api/builds/{request_id}` 查询本人单条；他人 id 与不存在 id 同为 404 不泄露存在性，匿名 401，拒绝客户端传入身份或筛选参数。返回请求 ID、北京时间日期、状态与统一文案（已预留·尚未提交/提交结果待核实/未提交/已提交·待查实际编译结果）、已确认 run ID（十进制字符串）及固定仓库 run 链接、下载状态与产物限期提示。已提交不等于编译成功；产物是否存在、未过期及下载权限以 GitHub 运行页面为准，不提供自动下载或未验证直链。退出清空记录，不开真实调度，不消耗构建额度。离线门禁与验收顺序见 docs/OFFLINE_READINESS.md。

## 部署包（2026-12-22 接手轮次新增）

无秘密部署模板在 `deploy/`：固定版本 Gunicorn、systemd 单元
（专用账户、单 worker、Unix socket、启动前预检）、同源 nginx
模板（日志不记查询字符串）、环境变量模板与部署/回滚顺序。
`prototype/deploy_preflight.py` 只输出错误代码，不打印配置值、
不创建数据库。新增 `GET /api/health` 只返回 `{"status":"ok"}`，
仍受精确 Host 检查。以上均为部署准备，不代表已上线；真实域名、
承载环境与 OAuth 配置仍待所有者指定和批准。

### 部署加固（ChatGPT 接回）

生产模板以 deploy/README.md 为准：独立白名单静态目录、root:root 0600 环境文件、代理专用组、私有状态目录、精确 Host、Gunicorn 关闭访问日志。CI 增加真实临时 TLS/Nginx/Gunicorn 联合验收；真实域名、systemd 服务及 OAuth 不在本次测试覆盖范围内。不要将仓库根目录暴露为 web root。
