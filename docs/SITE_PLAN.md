# 牛马 OpenWrt 站点规划

一句话：照 openwrt.ai 的在线定制流程，做自己的双分类（x86/64 软路由 +
光猫）编译站，页面轻、后端小、秘密只在服务器，编译能力与额度才是壁垒。

## 分类架构

- 数据驱动：`index.html` 内 `CATEGORIES` 配置数组渲染分类 Tab 与面板，
  现有 `x86`（软路由）、`pon`（光猫）两类；新增分类只加一条配置
  （见 `docs/CATEGORIES.md`），不改渲染逻辑。
- 每分类六步：选设备（型号搜索）→ 常用包点选 → 自定义包名 →
  代理插件单选 → 系统设置 → 配置摘要。编译按钮在真调度打通前诚实禁用。

## 页面结构

顶栏菜单（分类/目录/规则/记录/仓库/主题/登录）→ Hero → 登录卡 →
分类定制 → 495 包目录 → 编译规则 → 最近记录 → 仓库页脚。
默认浅色、深色可切换并记忆；手机优先。

## 性能预算（低占用、流畅）

- 单文件静态页：无外部 CDN/字体/框架，CSS/JS 内联，
  `index.html` 约 44 KB（gzip 约 15 KB），预算上限 150 KB（gzip 前）。
- 图片只用内联 SVG/系统图标；动画只用 transform/opacity，
  尊重 `prefers-reduced-motion`。
- 长列表（495 包）搜索过滤 + 最多渲染 60 条，不一次全渲染。
- nginx：HTML 不长缓存（`no-cache`），静态资源可缓存；
  后端单 worker gunicorn + SQLite，不新增常驻进程，1 核 1G 可跑。

## 安全模型

- 前端零秘密：无 token/密钥/内部地址；配置摘要不含密码明文。
- 核心逻辑与数据在后端：OAuth PKCE、同源 Cookie、额度与任务台账
  均在服务器；个人数据接口需登录才返回。
- nginx 安全头：CSP（内联脚本用 sha256 hash 白名单，改内联脚本后
  须重算 hash 更新配置）、`X-Content-Type-Options: nosniff`、
  `X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`；
  样式为内联，故 `style-src 'unsafe-inline'`（取舍：样式注入风险低，
  脚本不放开 unsafe-inline）。
- 限流：`/api/login` 与 `/api/` 按真实访客 IP（Cloudflare
  `CF-Connecting-IP`，直连回退源站 IP）`limit_req`，阈值宽松不误伤真人。
- 目录不列（`autoindex off` 默认）、敏感路径（`.env`/`.git`/备份文件）404。
- Cloudflare Bot Fight 保持开启（所有者要求防机器人）；
  `/api/*` Page Rule 缓存绕过。

## 防 AI 扫/抄（如实说明）

能做的已做：`robots.txt` 禁止 GPTBot/ClaudeBot/CCBot 等 AI 爬虫 +
meta `noai`、Bot Fight、接口登录墙、前端无秘密与核心逻辑。
说清边界：网页外观与文案别人能仿，混淆/加密前端代码挡不住且伤性能，
不用；真正的壁垒是后端编译能力、账号额度、设备适配与数据，
这些不在前端，扫不走。

## 后续路线

1. 管理员真编译：独立最小权限调度凭据 + 软件包锁 + 不可变 ref 核实，
   先单次试点再开放提交按钮。
2. 任务状态与下载闭环真实核对（产物过期诚实提示已有）。
3. 普通用户受控开放：每天 2 次（北京时间零点重置），管理员不限额。
4. 新分类按 `docs/CATEGORIES.md` 接入；TYFZA1/x86 真机验收。
5. OTA 完整集成（stable 清单在验收前保持空/禁用）。
