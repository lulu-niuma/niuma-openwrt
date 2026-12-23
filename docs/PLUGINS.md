# 插件目录数据来源

不抄第三方编译站的插件大全，数据来自 OpenWrt 官方与本站实测目录。

## x86/64（官方）
- 来源：OpenWrt 官方软件包索引，版本 25.12.6（与 x86 构建一致），架构 x86_64。
- 索引 URL：`https://downloads.openwrt.org/releases/25.12.6/packages/x86_64/{luci,packages,base,routing,telephony}/index.json`
  与 `https://downloads.openwrt.org/releases/25.12.6/targets/x86/64/packages/index.json`。
- 生成：`python3 tools/fetch_official_plugins.py [版本]` → `catalog/official-plugins.json`
  （只收 luci-app-* / luci-theme-* 与常用工具，不收底层库；抓取日期与 URL 记在 JSON 里）。
- 状态：原允许列表 5 个（htop/iperf3/curl/tcpdump/luci-app-ddns）标「已验证」；
  其余标「待验证」= 真编译未开、未实测能编，不代表可选即可用。

## 光猫
- 现有 PonWRT 495 包目录 `catalog/tyfza1-baseline-packages.json`（实测已编译）。

## 代理类（第三方源）
- PassWall / PassWall2 / OpenClash / Nikki / HomeProxy / SSR-Plus 官方索引没有，
  页面单独一组标注「第三方源」，保持单选；接入真编译时再逐个核源与验证。
