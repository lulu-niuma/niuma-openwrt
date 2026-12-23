# 设备分类与新增分类说明

参考站：https://openwrt.ai/（Kwrt 在线定制编译）。本站照其流程做自己的：
分类 Tab → ①选设备 ②常用软件包 ③自定义包名 ④代理插件单选
⑤系统设置（后台地址/密码、主题、IPv6、旁路由等）⑥配置摘要。
编译提交保持关闭（`NIUMA_ENABLE_BUILDS=0`），面板只做预选与摘要，
不提交任务、不造假状态。

## 现有分类

| id | 分类 | 设备 | 包集来源 | 默认代理 |
| --- | --- | --- | --- | --- |
| `x86` | x86 / 64 软路由 | 通用 x86/64 | 允许列表（htop/iperf3/curl/tcpdump/DDNS） | 无 |
| `pon` | 光猫 | 天邑 TYFZA1 2.5G | 495 个已编译包目录搜索勾选 | PassWall2 |

## 新增一个分类（以后加设备类型时）

只改 `index.html` 里 `CATEGORIES` 配置数组，渲染逻辑不用动：

1. 往 `CATEGORIES` 加一条：
   - `id`：短标识（小写字母），面板 id 自动为 `cat-<id>`，
     菜单链接用 `#cat-<id>` 并加 `data-cat-link="<id>"`。
   - `name` / `icon` / `desc` / `intro` / `badges`：展示文案。
   - `devices`：`[{id, name, note}]`，型号搜索自动过滤，可多台。
   - `packages` + `packageSource`：`"allowlist"` 用自带包列表；
     新包集来源需在渲染函数里加一个分支。
   - `defaultProxy`：`none/passwall/passwall2/openclash/nikki/homeproxy/ssr-plus`。
   - `options`：`efi`（镜像类型）、`overlay`（容量）、`pon`（PON 提示+
     快速打包区）等开关，按设备类型开。
   - `links` / `note`：管理员入口链接与诚实说明。
2. 导航菜单加一个 `<a href="#cat-<id>" data-cat-link="<id>">名称</a>`。
3. 真编译接入前，编译按钮保持禁用态文案，不得造假提交；
   新设备的构建 workflow、包源锁、真机验收另行走交接流程。
4. 更新 `prototype/test_platform.cjs` 断言并跑本地测试。

## 边界

- 不同分类的固件严禁跨设备刷写（架构/Flash/驱动/校准不同）。
- 光猫 PON 制式、LOID、VLAN、PPPoE 必须从旧光猫抄录，不可猜。
- 代理插件只装一个，避免冲突。
