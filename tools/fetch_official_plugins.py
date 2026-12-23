#!/usr/bin/env python3
"""从 OpenWrt 官方软件包索引生成插件目录 catalog/official-plugins.json。

来源（官方，非第三方站点）：
  https://downloads.openwrt.org/releases/<版本>/packages/x86_64/<feed>/index.json
  https://downloads.openwrt.org/releases/<版本>/targets/x86/64/packages/index.json
只收 luci-app-* / luci-theme-* 与常用工具包，不收底层库。
用法：python3 tools/fetch_official_plugins.py [版本]（默认与 x86 构建一致的 25.12.6）
"""
import json, sys, urllib.request, datetime, pathlib

VER = sys.argv[1] if len(sys.argv) > 1 else "25.12.6"
BASE = f"https://downloads.openwrt.org/releases/{VER}"
FEEDS = ["luci", "packages", "base", "routing", "telephony"]
URLS = [f"{BASE}/packages/x86_64/{f}/index.json" for f in FEEDS] + \
       [f"{BASE}/targets/x86/64/packages/index.json"]

ZH = {
 "luci-app-ddns":"DDNS 动态域名","luci-app-adblock":"广告过滤","luci-app-adblock-fast":"广告过滤（快速）",
 "luci-app-adguardhome":"AdGuard Home 去广告","luci-app-aria2":"Aria2 下载","luci-app-samba4":"Samba 文件共享",
 "luci-app-ksmbd":"KSMBD 文件共享","luci-app-transmission":"Transmission 下载","luci-app-dockerman":"Docker 管理",
 "luci-app-filebrowser":"文件浏览器","luci-app-filemanager":"文件管理","luci-app-openlist":"OpenList 网盘",
 "luci-app-minidlna":"DLNA 媒体服务","luci-app-upnp":"UPnP 自动端口","luci-app-wol":"网络唤醒",
 "luci-app-mwan3":"多拨负载均衡","luci-app-sqm":"SQM 流量整形","luci-app-qos":"QoS 限速",
 "luci-app-smartdns":"SmartDNS","luci-app-https-dns-proxy":"HTTPS DNS 代理","luci-app-nextdns":"NextDNS",
 "luci-app-unbound":"Unbound DNS","luci-app-openvpn":"OpenVPN","luci-app-softether":"SoftEther VPN",
 "luci-app-ocserv":"OpenConnect VPN","luci-app-tailscale-community":"Tailscale 组网",
 "luci-app-frpc":"FRP 内网穿透客户端","luci-app-frps":"FRP 内网穿透服务端","luci-app-cloudflared":"Cloudflare 隧道",
 "luci-app-statistics":"系统统计图表","luci-app-nlbwmon":"流量统计","luci-app-vnstat2":"流量统计 vnStat",
 "luci-app-ttyd":"网页终端","luci-app-watchcat":"断网自动重启","luci-app-wifischedule":"WiFi 定时开关",
 "luci-app-advanced-reboot":"高级重启","luci-app-attendedsysupgrade":"在线升级","luci-app-package-manager":"软件包管理",
 "luci-app-firewall":"防火墙","luci-app-banip":"IP 黑名单防护","luci-app-acme":"ACME 证书",
 "luci-app-chrony":"NTP 时间同步","luci-app-hd-idle":"硬盘休眠","luci-app-p910nd":"打印服务",
 "luci-app-mosquitto":"MQTT 服务","luci-app-udpxy":"IPTV 组播转单播","luci-app-omcproxy":"组播代理",
 "luci-app-lxc":"LXC 容器","luci-app-rustdesk-server":"RustDesk 远程桌面","luci-app-v2raya":"v2rayA",
 "luci-app-tor":"Tor","luci-app-privoxy":"Privoxy 代理","luci-app-tinyproxy":"Tinyproxy 代理",
 "luci-app-squid":"Squid 代理","luci-app-librespeed":"测速服务","luci-app-commands":"自定义命令",
 "luci-app-uhttpd":"Web 服务器设置","luci-app-snmpd":"SNMP 监控","luci-app-nut":"UPS 监控",
 "htop":"htop 资源监控","iperf3":"iperf3 测速","curl":"curl 网络工具","tcpdump":"tcpdump 抓包",
 "nano":"nano 编辑器","vim":"vim 编辑器","bash":"bash","git":"git","python3":"Python 3",
 "docker":"Docker","docker-compose":"Docker Compose","wireguard-tools":"WireGuard 工具",
 "bind-dig":"dig DNS 查询","ethtool":"网卡工具","iftop":"iftop 流量监控","nload":"nload 流量监控",
 "jq":"jq JSON 工具","rsync":"rsync 同步","openssh-sftp-server":"SFTP 服务","usbutils":"USB 工具",
 "pciutils":"PCI 工具","luci-i18n-base-zh-cn":"中文语言包",
}
GROUPS = [
 ("网络", ["luci-app-mwan3","luci-app-sqm","luci-app-qos","luci-app-pbr","luci-app-upnp","luci-app-wol",
   "luci-app-usteer","luci-app-dawn","luci-app-travelmate","luci-app-wifischedule","luci-app-wifihistory",
   "luci-app-bcp38","luci-app-natmap","luci-app-udpxy","luci-app-omcproxy","luci-app-ledtrig-rssi",
   "luci-app-ledtrig-switch","luci-app-ledtrig-usbport","luci-app-babeld","luci-app-bmx7","luci-app-olsr",
   "luci-app-olsr-services","luci-app-olsr-viz","luci-app-keepalived","luci-app-eoip","luci-app-lldpd"]),
 ("DDNS 与去广告", ["luci-app-ddns","luci-app-adblock","luci-app-adblock-fast","luci-app-adguardhome",
   "luci-app-smartdns","luci-app-https-dns-proxy","luci-app-nextdns","luci-app-unbound","luci-app-banip"]),
 ("文件与下载", ["luci-app-samba4","luci-app-ksmbd","luci-app-aria2","luci-app-transmission",
   "luci-app-filebrowser","luci-app-filemanager","luci-app-openlist","luci-app-minidlna","luci-app-hd-idle",
   "luci-app-p910nd","luci-app-usteer" ]),
 ("VPN 与穿透", ["luci-app-openvpn","luci-app-softether","luci-app-ocserv","luci-app-libreswan",
   "luci-app-strongswan-swanctl","luci-app-tailscale-community","luci-app-frpc","luci-app-frps",
   "luci-app-cloudflared","luci-app-v2raya","luci-app-tor","luci-app-privoxy","luci-app-tinyproxy",
   "luci-app-squid","luci-app-sshtunnel","luci-app-pagekitec","luci-app-xfrpc","luci-app-antiblock"]),
 ("监控工具", ["luci-app-statistics","luci-app-nlbwmon","luci-app-vnstat2","luci-app-ttyd",
   "luci-app-watchcat","luci-app-advanced-reboot","luci-app-attendedsysupgrade","luci-app-package-manager",
   "luci-app-firewall","luci-app-acl","luci-app-acme","luci-app-chrony","luci-app-commands",
   "luci-app-snmpd","luci-app-nut","luci-app-librespeed","luci-app-apinger","luci-app-irqbalance",
   "luci-app-email","luci-app-csshnpd","luci-app-fwknopd","luci-app-crowdsec-firewall-bouncer","luci-app-clamav"]),
 ("Docker 与服务", ["luci-app-dockerman","luci-app-lxc","luci-app-mosquitto","luci-app-uhttpd",
   "luci-app-radicale3","luci-app-rustdesk-server","luci-app-weechat","luci-app-openwisp",
   "luci-app-coovachilli","luci-app-rp-pppoe-server","luci-app-ser2net","luci-app-xinetd",
   "luci-app-ustreamer","luci-app-dump1090","luci-app-lorawan-basicstation","luci-app-dcwapd"]),
]
TOOLS = ["htop","iperf3","curl","tcpdump","nano","vim","bash","git","python3","docker","docker-compose",
 "wireguard-tools","bind-dig","ethtool","iftop","nload","jq","rsync","openssh-sftp-server","usbutils",
 "pciutils","luci-i18n-base-zh-cn"]
VERIFIED = {"htop","iperf3","curl","tcpdump","luci-app-ddns"}  # 已有 x86 允许列表实测

def main():
    pkgs = {}
    for url in URLS:
        with urllib.request.urlopen(url, timeout=60) as r:
            pkgs.update(json.load(r)["packages"])
    apps = sorted(p for p in pkgs if p.startswith("luci-app-") and p != "luci-app-example")
    themes = sorted(p for p in pkgs if p.startswith("luci-theme-"))
    grouped, seen = [], set()
    for name, members in GROUPS:
        items = []
        for p in members:
            if p in pkgs and p not in seen:
                seen.add(p)
                items.append({"pkg": p, "zh": ZH.get(p, p.replace("luci-app-", "")), "source": "官方",
                              "status": "已验证" if p in VERIFIED else "待验证"})
        grouped.append({"group": name, "items": items})
    rest = [p for p in apps if p not in seen]
    if rest:
        grouped.append({"group": "其他官方插件", "items": [
            {"pkg": p, "zh": ZH.get(p, p.replace("luci-app-", "")), "source": "官方", "status": "待验证"} for p in rest]})
    grouped.append({"group": "常用工具", "items": [
        {"pkg": p, "zh": ZH.get(p, p), "source": "官方",
         "status": "已验证" if p in VERIFIED else "待验证"} for p in TOOLS if p in pkgs]})
    grouped.append({"group": "主题", "items": [
        {"pkg": p, "zh": p.replace("luci-theme-", "") + " 主题", "source": "官方", "status": "待验证"} for p in themes]})
    out = {"source": "OpenWrt 官方软件包索引", "version": VER, "arch": "x86_64",
           "urls": URLS, "fetched": datetime.date.today().isoformat(),
           "note": "代理类插件官方没有，不在此目录；页面单独标注第三方源。待验证=真编译未开，未实测能编。",
           "groups": grouped}
    path = pathlib.Path(__file__).resolve().parent.parent / "catalog" / "official-plugins.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    total = sum(len(g["items"]) for g in grouped)
    print(f"{path}: {total} items, {len(grouped)} groups, luci-app={len(apps)} themes={len(themes)}")

if __name__ == "__main__":
    main()
