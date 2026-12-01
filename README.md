# GitHub Radar

> 每天静默收集 GitHub 上过去 24 小时冒头的开源项目，周五下午让 AI 写一份中文周刊，发到你的邮箱。

![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10%2B-informational)
![deps](https://img.shields.io/badge/dependencies-stdlib%20only-brightgreen)

## 功能

- **每日蓄水**：按兴趣方向抓取 GitHub Search API，去重后写入周池，不发通知
- **周五周报**：按 Star 增速取 Top N，调用任意 OpenAI 兼容接口生成中文亮点，SMTP 发送
- **网页勾选面板**：勾选方向、填自定义关键词，保存即生效（配置接口自带）
- **零常驻**：两个脚本由 cron / systemd timer 拉起，跑完即退；只有配置接口是一个几十 MB 以内的小服务
- **可断点**：发送成功才清空周池，失败保留数据下次再发

## 架构

```mermaid
flowchart LR
    U["浏览器<br/>/radar/ 面板"] -->|GET/POST| API["config_api.py<br/>127.0.0.1:8788"]
    API --> CFG["radar_config.json"]
    T1["07:30 定时"] --> F["fetch_daily.py"]
    F -->|GitHub Search API| GH["GitHub"]
    F --> CFG
    F --> POOL["weekly_pool.json"]
    T2["周五 17:00"] --> W["send_weekly.py"]
    W --> POOL
    W --> AI["LLM API<br/>OpenAI 兼容"]
    W --> MAIL["SMTP"]
```

## 目录结构

```
github-radar/
├── radar/
│   ├── fetch_daily.py          # 每日抓取与去重
│   └── send_weekly.py          # 周报生成与发送（--test 可手动测）
├── web/
│   └── radar.html              # 勾选面板（纯静态）
├── server/
│   └── config_api.py           # 极简配置读写接口
├── examples/
│   ├── radar.env.example       # 邮箱 / Key 模板
│   ├── config.example.json     # 兴趣方向模板
│   ├── nginx-radar.conf        # 面板与接口的 Nginx 片段
│   └── cron.d-github-radar     # cron 写法（与 systemd timer 二选一）
├── deploy/
│   ├── install.sh              # 一键安装
│   ├── github-radar-*.service  # 单次任务
│   ├── github-radar-*.timer    # 定时器
│   └── rollback.md             # 回滚
├── tests/                      # unittest，无需网络
├── requirements.txt
├── LICENSE
└── .gitignore
```

## 快速开始

```bash
git clone https://github.com/<you>/github-radar.git
cd github-radar
sudo bash deploy/install.sh
```

安装脚本会建目录、装脚本、启用两个 timer，并生成 `/etc/github-radar/radar.env`。

### 1. 填配置

```bash
sudo nano /etc/github-radar/radar.env
```

| 变量 | 必填 | 说明 |
|---|---|---|
| `GITHUB_TOKEN` | 否 | 不填也能跑（未认证额度更小） |
| `SMTP_HOST/PORT/USER/PASS` | 是 | Gmail 需应用专用密码 |
| `MAIL_TO` | 是 | 可逗号分隔多个收件人 |
| `AI_BASE_URL/AI_API_KEY/AI_MODEL` | 是 | 任意 OpenAI 兼容接口 |
| `AI_FALLBACK_*` | 否 | 主模型失败时的备用 |

### 2. 运行

```bash
# 手动蓄水一次
python3 /opt/github-radar/fetch_daily.py

# 生成并发送测试周报（不清空周池）
python3 /opt/github-radar/send_weekly.py --test

# 查看定时器
systemctl list-timers 'github-radar-*'
```

### 3. 面板（可选）

把 `examples/nginx-radar.conf` 合并进站点 `server {}`，生成 Basic Auth 密码文件：

```bash
sudo htpasswd -c /etc/nginx/.htpasswd_radar yourname
sudo systemctl start github-radar-config
sudo nginx -t && sudo systemctl reload nginx
```

然后访问 `https://your-domain/radar/` 勾选兴趣方向。

## 运行数据

| 路径 | 内容 |
|---|---|
| `/etc/github-radar/radar.env` | 密钥（600） |
| `/etc/github-radar/radar_config.json` | 面板保存的配置 |
| `/var/lib/github-radar/weekly_pool.json` | 本周蓄水池 |
| `/var/lib/github-radar/seen.json` | 已推送去重表 |
| `/var/log/github-radar.log` | 运行日志 |

路径都可用 `RADAR_ENV` / `RADAR_CONFIG` / `RADAR_POOL` / `RADAR_SEEN` 覆盖。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

测试不访问网络，也不需要真实 Key。

## 安全提醒

- `radar.env` 含邮箱授权码与模型 Key，权限保持 `600`，不要提交
- 配置接口只监听 `127.0.0.1`，前面必须有 Basic Auth 或等价鉴权
- 面板不要暴露给不信任的人，否则别人可以改你的抓取方向

## 参考与致谢

本项目基于公开文档与通用实践独立实现，未复制任何完整第三方源码：

- GitHub REST API — Search repositories 文档：https://docs.github.com/en/rest/search
- OpenAI Chat Completions 兼容格式：https://platform.openai.com/docs/api-reference
- Python 标准库 `http.server` / `smtplib` / `urllib` 文档
- 感谢所有公开分享爬虫与周报思路的开发者

## License

MIT
