# 回滚

```bash
sudo systemctl disable --now github-radar-fetch.timer github-radar-weekly.timer github-radar-config
sudo rm -f /etc/systemd/system/github-radar-fetch.service /etc/systemd/system/github-radar-fetch.timer \
           /etc/systemd/system/github-radar-weekly.service /etc/systemd/system/github-radar-weekly.timer \
           /etc/systemd/system/github-radar-config.service
sudo systemctl daemon-reload
sudo rm -rf /opt/github-radar /var/www/github-radar /var/lib/github-radar
# 配置文件按需保留：/etc/github-radar/
```

Nginx 侧删除 `examples/nginx-radar.conf` 对应的 location 后：

```bash
sudo nginx -t && sudo systemctl reload nginx
```
