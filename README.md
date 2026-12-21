# 牛马 OpenWrt 编译平台

仅管理员手动触发，使用 GitHub 公开仓库标准 ubuntu-24.04 Runner。禁止付费 Runner、公开匿名任务队列及自动刷机。仅供测试的产物默认保留 7 天，不自动发布正式版本。

| 设备 | 编译后端 | 当前阶段 |
|---|---|---|
| x86/64 generic | OpenWrt 25.12.6 官方 ImageBuilder，锁定 SHA256 | 测试工作流 |
| TYFZA1 2.5G | [niuma-ponwrt](https://github.com/lulu-niuma/niuma-ponwrt) 的原生源码构建 | 基线编译，定制依赖待验证 |

x86 首次验证固定使用已核实下载文件的 25.12.6，不宣称为最新版；更新时先验证官方版本与校验值。Actions → Build OpenWrt x86 test image → Run workflow → base 或 diagnostics。输出仅用于 x86/64，严禁刷入光猫。

TYFZA1：在 niuma-ponwrt 的 Actions → Build TYFZA1 firmware 手动选择 build_only=true；保持原作者 main 同步，后续定制在独立分支。不得修改光猫校准、U-Boot、光口驱动、运营商配置。PassWall 1、Xray、Sing-box 等须通过兼容性与容量验证后再加入。基线成功不代表定制成功或真机验收通过。

后续：设备目录、插件兼容矩阵、上游更新检查、中文页面。网页不保存访问令牌，不直接接受匿名编译。
