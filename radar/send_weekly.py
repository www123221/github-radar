#!/usr/bin/env python3
"""周五周报：从周池筛选 Star 增速 Top 12，AI 中文总结，SMTP 发送。"""
import json, os, re, smtplib, sys, time, urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
from datetime import datetime, timezone

ENV_FILE = os.environ.get('RADAR_ENV', '/etc/github-radar/radar.env')
POOL = os.environ.get('RADAR_POOL', '/var/lib/github-radar/weekly_pool.json')
PREVIEW = '/tmp/github-radar-preview.html'
TOP_N = 12

def load_env():
    env = {}
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, _, v = line.partition('=')
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def load_pool():
    try:
        with open(POOL, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {'week_start': '', 'items': []}

def save_pool(obj):
    tmp = POOL + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, POOL)

def velocity(it):
    try:
        created = datetime.fromisoformat(it['created_at'].replace('Z', '+00:00'))
        days = max((datetime.now(timezone.utc) - created).total_seconds() / 86400, 1)
    except Exception:
        days = 7
    return it.get('stars', 0) / days

def pick(items, n=TOP_N):
    seen, out = set(), []
    for it in sorted(items, key=velocity, reverse=True):
        if it['full_name'] in seen:
            continue
        seen.add(it['full_name']); out.append(it)
        if len(out) >= n:
            break
    return out

def ai_summarize(items, env):
    base = env.get('AI_BASE_URL', '').rstrip('/')
    key = env.get('AI_API_KEY', '')
    model = env.get('AI_MODEL', '')
    if not (base and key and model):
        return {}
    payload = {
        'model': model,
        'temperature': 0.3,
        'messages': [
            {'role': 'system', 'content': '你是中文技术编辑。根据给定 GitHub 项目，输出严格 JSON 数组，不要多余文字。'},
            {'role': 'user', 'content': (
                '为下面每个项目写两句中文：highlight（一句话亮点，≤28字）和 reason（适合折腾的理由，≤40字）。'
                '输出格式：[{"full_name":"...","highlight":"...","reason":"..."}]。项目：\n' +
                json.dumps([{'full_name': i['full_name'], 'description': i.get('description', ''),
                             'language': i.get('language', ''), 'stars': i.get('stars', 0),
                             'topics': i.get('topics', [])} for i in items], ensure_ascii=False)
            )},
        ],
    }
    attempts = [(base, key, model)]
    fb_base = env.get('AI_FALLBACK_BASE', '').rstrip('/')
    fb_key = env.get('AI_FALLBACK_KEY', '')
    fb_model = env.get('AI_FALLBACK_MODEL', '')
    if fb_base and fb_key and fb_model:
        attempts.append((fb_base, fb_key, fb_model))
    if 'googleapis' in base:
        for gm in ['gemini-3.5-flash', 'gemini-4-hydrogen', 'gemini-3.8-flash']:
            attempts.append((base, key, gm))
    for b, k, mname in attempts:
        payload['model'] = mname
        req = urllib.request.Request(b + '/chat/completions',
            data=json.dumps(payload).encode(), headers={
                'Content-Type': 'application/json', 'Authorization': 'Bearer ' + k})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                txt = json.load(r)['choices'][0]['message']['content']
            m = re.search(r'\[.*\]', txt, re.S)
            if not m:
                continue
            out = {}
            for row in json.loads(m.group(0)):
                out[row.get('full_name', '')] = row
            if out:
                print('[i] AI 使用模型: %s' % mname)
                return out
        except Exception as e:
            print('[!] 模型 %s 失败: %s' % (mname, e))
    print('[!] AI 全部失败，用默认模板')
    return {}

def esc(s):
    return (str(s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;'))

def render(items, ai, week_start):
    cards = []
    for idx, it in enumerate(items, 1):
        info = ai.get(it['full_name'], {})
        highlight = info.get('highlight') or (it.get('description') or '暂无简介')[:36] or '暂无简介'
        reason = info.get('reason') or '本周活跃度较高，值得一看。'
        tags = ''.join('<span class="tag">%s</span>' % esc(t) for t in it.get('topics', [])[:3])
        cards.append('''
        <div class="card">
          <div class="rank">%02d</div>
          <div class="body">
            <a class="name" href="%s">%s</a>
            <div class="meta">★ %s · %s · %s</div>
            <p class="hl">%s</p>
            <p class="why">%s</p>
            <div class="tags">%s</div>
          </div>
        </div>''' % (idx, esc(it['html_url']), esc(it['full_name']),
                     format(it.get('stars', 0), ','), esc(it.get('language') or '—'),
                     esc(it.get('category', '')), esc(highlight), esc(reason), tags))
    return '''<!doctype html><html><head><meta charset="utf-8">
<style>
body{margin:0;background:#eef1f6;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#1f242d}
.wrap{max-width:640px;margin:0 auto;padding:24px 16px 40px}
.hero{background:#fff;border-radius:22px;padding:22px;box-shadow:0 10px 24px rgba(31,36,45,.08)}
.hero h1{margin:0 0 6px;font-size:20px}
.hero p{margin:0;color:#5b6472;font-size:13px}
.card{display:flex;gap:12px;background:#fff;border-radius:18px;padding:16px;margin-top:12px;box-shadow:0 8px 18px rgba(31,36,45,.06)}
.rank{font-size:18px;font-weight:700;color:#9aa3b2;min-width:28px}
.name{font-size:15px;font-weight:700;color:#3b4bd8;text-decoration:none;word-break:break-all}
.meta{font-size:12px;color:#8a93a3;margin-top:4px}
.hl{margin:8px 0 4px;font-size:14px;line-height:1.6}
.why{margin:0;font-size:13px;color:#5b6472;line-height:1.6}
.tags{margin-top:8px}
.tag{display:inline-block;font-size:11px;color:#5b6472;background:#eef1f6;border-radius:8px;padding:2px 8px;margin-right:6px}
.foot{margin-top:18px;font-size:12px;color:#8a93a3;text-align:center}
</style></head><body><div class="wrap">
<div class="hero"><h1>周末实验室开源周刊</h1>
<p>%s · 本周共 %d 个项目，按 Star 增速精选 Top %d</p></div>
%s
<p class="foot">由 zishuo 的 GitHub 雷达自动生成 · 每周五 17:00</p>
</div></body></html>''' % (esc(week_start or datetime.now().strftime('%Y-%m-%d')), len(items), len(items), ''.join(cards))

def send_mail(env, subject, html, test=False):
    host = env.get('SMTP_HOST', '')
    user = env.get('SMTP_USER', '')
    pwd = env.get('SMTP_PASS', '')
    to = env.get('MAIL_TO', '')
    port = int(env.get('SMTP_PORT', '465') or 465)
    recipients = [x.strip() for x in to.split(',') if x.strip()]
    if not (host and user and pwd and to):
        return False, 'SMTP 未配置'
    if 'yourname@' in user or 'your-app-password' in pwd or 'yourname@' in to:
        return False, '邮箱还是占位符，请先填 RADAR_ENV 指向的配置文件'
    msg = MIMEMultipart('alternative')
    msg['Subject'] = Header(('[测试] ' if test else '') + subject, 'utf-8')
    msg['From'] = user
    msg['To'] = ', '.join(recipients)
    msg.attach(MIMEText(html, 'html', 'utf-8'))
    try:
        if port == 465:
            s = smtplib.SMTP_SSL(host, port, timeout=30)
        else:
            s = smtplib.SMTP(host, port, timeout=30); s.starttls()
        s.login(user, pwd)
        s.sendmail(user, recipients, msg.as_string())
        s.quit()
        return True, 'sent'
    except Exception as e:
        return False, str(e)[:200]

def main():
    test = '--test' in sys.argv
    env = load_env()
    pool = load_pool()
    items = pool.get('items', [])
    if not items:
        print('[i] 周池为空，不发信'); return 0
    picked = pick(items)
    ai = ai_summarize(picked, env)
    html = render(picked, ai, pool.get('week_start', ''))
    open(PREVIEW, 'w', encoding='utf-8').write(html)
    subject = '周末实验室开源周刊 · ' + datetime.now().strftime('%m-%d')
    ok, msg = send_mail(env, subject, html, test=test)
    if ok:
        print('[ok] 已发送 %d 个项目 (%s)' % (len(picked), 'test' if test else 'weekly'))
        if not test:
            save_pool({'week_start': datetime.now().strftime('%Y-%m-%d'), 'items': []})
            print('[ok] 周池已清空')
    else:
        print('[!] 未发送: %s' % msg)
        print('[i] 预览已写入 %s，可直接打开看效果' % PREVIEW)
    return 0

if __name__ == '__main__':
    sys.exit(main())
