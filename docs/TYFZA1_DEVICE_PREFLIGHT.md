# TYFZA1 2.5G 定制固件真机验收（第一阶段：不刷机）

当前测试固件已经通过构建和离线校验。真机容量、启动、PON 注册、联网与 FIT 签名真实性尚未完成验收。此文仅为现有 PonWRT 光猫的非刷写检查，不适用于原厂固件首次安装。

- 构建： https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50819566336
- 测试产物（需登录）： https://github.com/lulu-niuma/niuma-ponwrt/actions/runs/50819566336/artifacts/17452834715
- 离线报告： https://github.com/lulu-niuma/niuma-openwrt/actions/runs/50840821788
- 仅取解压后的 `release/sysupgrade.bin`（不是整个 ZIP、Telnet 安装包或其他板型文件）。
- 文件大小：40,192,314 字节。
- SHA-256：`91c416e8488e17c1dfa7ad734f6f0109a32024cf5c36d3520bdc814fd3f810ac`。

## 先准备

确认本机已经运行支持 factory-v1 存储格式的 TYFZA1 PonWRT，且有可用的原厂 NAND/U-Boot 备份。先在 LuCI 下载当前配置备份并保存到电脑（包含敏感宽带配置，不能上传公开仓库）。若当前宽带正常，不更改 WAN、LAN、LOID、VLAN、光口模式或校准数据。

在光猫 SSH 中检查 `df -k /tmp` 和 `free -m`，确保有足够的临时空间和可用内存后，将单独的 sysupgrade.bin 上传到 `/tmp/niuma-test-sysupgrade.bin`。不要上传整个 ZIP 到光猫。上传只是临时文件，不刷写 Flash。

## 只读检查及 sysupgrade 测试

```sh
set -e
image=/tmp/niuma-test-sysupgrade.bin
board=$(cat /tmp/sysinfo/board_name)
printf 'Board: %s\n' "$board"
[ "$board" = 'tianyi,tyfza1-2p5g' ] || { echo 'Wrong board; stop'; exit 1; }
[ "$(wc -c < "$image")" -eq 40192314 ]
printf '%s  %s\n' '91c416e8488e17c1dfa7ad734f6f0109a32024cf5c36d3520bdc814fd3f810ac' "$image" | sha256sum -c -
sysupgrade -T "$image"
echo 'Board and storage preflight passed; NOT flashed'
```

这里只允许 `sysupgrade -T` 测试模式。现有 PonWRT 的 platform_check_image 会检查板型、存储格式、当前启动槽、内核大小、UBI 可分配容量以及至少 16 MiB 可写空间；检查过程中可能写临时元数据到 /tmp，但不刷 Flash。禁止 -F，禁止执行不带 -T 的 sysupgrade。若失败，停止并记录错误，不强制升级。上述通过也不等于验证了 FIT 签名真实性或真实启动。

## 后续真机验收（另行确认后执行）

确认恢复条件、签名及容量后，才由设备所有者决定是否升级。升级后检查启动、LuCI、原有光口注册、原宽带 PPPoE/VLAN、IPv4/IPv6、WiFi、硬件加速、PassWall/Xray 功能及配置恢复。任何异常均停止正式发布。不要自动修改生产设备，不将此测试产物加入 OTA stable。
