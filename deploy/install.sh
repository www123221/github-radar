#!/usr/bin/env bash
# 安装 GitHub Radar（需 root）
# 用法：sudo bash deploy/install.sh [/path/to/repo]
set -euo pipefail
REPO_DIR="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
[[ $EUID -eq 0 ]] || { echo "请用 root 运行" >&2; exit 1; }

echo "[1/5] 创建目录与脚本"
install -d /opt/github-radar /etc/github-radar /var/lib/github-radar /var/www/github-radar
install -m 755 "$REPO_DIR/radar/fetch_daily.py" /opt/github-radar/fetch_daily.py
install -m 755 "$REPO_DIR/radar/send_weekly.py" /opt/github-radar/send_weekly.py
install -m 755 "$REPO_DIR/server/config_api.py" /opt/github-radar/config_api.py
install -m 644 "$REPO_DIR/web/radar.html" /var/www/github-radar/radar.html

echo "[2/5] 初始化配置"
if [[ ! -f /etc/github-radar/radar.env ]]; then
  install -m 600 "$REPO_DIR/examples/radar.env.example" /etc/github-radar/radar.env
  echo "  已生成 /etc/github-radar/radar.env，请填写 Key 与邮箱"
fi
if [[ ! -f /etc/github-radar/radar_config.json ]]; then
  install -m 644 "$REPO_DIR/examples/config.example.json" /etc/github-radar/radar_config.json
fi
[[ -f /var/lib/github-radar/weekly_pool.json ]] || echo '{"week_start":"","items":[]}' > /var/lib/github-radar/weekly_pool.json

echo "[3/5] 安装 systemd 单元"
install -m 644 "$REPO_DIR"/deploy/github-radar-*.service "$REPO_DIR"/deploy/github-radar-*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now github-radar-fetch.timer github-radar-weekly.timer

echo "[4/5] 配置接口（可选）"
cat > /etc/systemd/system/github-radar-config.service <<'UNIT'
[Unit]
Description=GitHub Radar - config API
After=network.target

[Service]
ExecStart=/usr/bin/python3 /opt/github-radar/config_api.py
Restart=always
RestartSec=3
MemoryMax=64M
NoNewPrivileges=true
ProtectSystem=full
ReadWritePaths=/etc/github-radar

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now github-radar-config

echo "[5/5] 完成"
echo "  每日抓取：systemctl list-timers github-radar-fetch.timer"
echo "  周报：    systemctl list-timers github-radar-weekly.timer"
echo "  手动测试：python3 /opt/github-radar/send_weekly.py --test"
echo "  面板：把 examples/nginx-radar.conf 合并进站点并配置 Basic Auth"
