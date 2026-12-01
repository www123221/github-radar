#!/usr/bin/env python3
"""每日静默蓄水：抓取 GitHub 近 24h 新项目/热门项目，追加到周池，不发信。"""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

CONFIG = os.environ.get('RADAR_CONFIG', '/etc/github-radar/radar_config.json')
ENV_FILE = os.environ.get('RADAR_ENV', '/etc/github-radar/radar.env')
POOL = os.environ.get('RADAR_POOL', '/var/lib/github-radar/weekly_pool.json')
SEEN = os.environ.get('RADAR_SEEN', '/var/lib/github-radar/seen.json')
SEEN_MAX = 4000

CATS = {
    'ai':         ('AI Agent & LLM 工具', 'topic:llm'),
    'roleplay':   ('Roleplay & 角色扮演前端', 'topic:roleplay'),
    'creative':   ('创意前端 & 网页小游戏', 'topic:game'),
    'selfhosted': ('轻量级自托管 & 运维工具', 'topic:self-hosted'),
    'security':   ('网络协议 & 安全', 'topic:security'),
}

def load_env():
    env = {}
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, _, v = line.partition('=')
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

def gh_search(q, token, per_page=10, sort='stars'):
    url = 'https://api.github.com/search/repositories?' + urllib.parse.urlencode({
        'q': q, 'sort': sort, 'order': 'desc', 'per_page': per_page})
    req = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'zishuo-github-radar',
    })
    if token:
        req.add_header('Authorization', 'Bearer ' + token)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r).get('items', [])

def main():
    env = load_env()
    cfg = load_json(CONFIG, {'categories': [], 'keywords': []})
    if not os.path.exists(ENV_FILE):
        print('[!] 缺少 %s，先按说明填写' % ENV_FILE); return 1
    cats = [c for c in cfg.get('categories', []) if c in CATS]
    kws = [k for k in cfg.get('keywords', []) if k]
    if not cats and not kws:
        print('[i] 配置为空，跳过'); return 0

    token = env.get('GITHUB_TOKEN', '')
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime('%Y-%m-%d')
    seen = load_json(SEEN, {})
    pool = load_json(POOL, {'week_start': datetime.now().strftime('%Y-%m-%d'), 'items': []})
    existing = {it['full_name'] for it in pool.get('items', [])}
    added = 0

    def take(items, cat_label):
        nonlocal added
        for it in items:
            fn = it.get('full_name')
            if not fn or fn in seen or fn in existing:
                continue
            pool['items'].append({
                'full_name': fn,
                'html_url': it.get('html_url'),
                'description': (it.get('description') or '')[:500],
                'stars': it.get('stargazers_count', 0),
                'language': it.get('language') or '',
                'created_at': it.get('created_at'),
                'pushed_at': it.get('pushed_at'),
                'topics': (it.get('topics') or [])[:6],
                'category': cat_label,
                'captured_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            })
            seen[fn] = datetime.now(timezone.utc).strftime('%Y-%m-%d')
            existing.add(fn)
            added += 1

    for key in cats:
        label, topic = CATS[key]
        try:
            take(gh_search('%s pushed:>%s stars:>5' % (topic, since), token), label)
        except Exception as e:
            print('[!] %s 抓取失败: %s' % (key, e))
        time.sleep(2)

    for kw in kws[:5]:
        try:
            take(gh_search('%s pushed:>%s stars:>10' % (kw, since), token, per_page=8), '自定义：' + kw)
        except Exception as e:
            print('[!] 关键词 %s 失败: %s' % (kw, e))
        time.sleep(2)

    try:
        take(gh_search('created:>%s stars:>10' % since, token, per_page=15), '24h 新项目')
    except Exception as e:
        print('[!] 新项目抓取失败: %s' % e)

    if len(seen) > SEEN_MAX:
        for k in list(seen)[:len(seen) - SEEN_MAX]:
            seen.pop(k, None)
    save_json(SEEN, seen)
    save_json(POOL, pool)
    print('[ok] 新增 %d 个，池中共 %d 个（%s）' % (added, len(pool['items']), POOL))
    return 0

if __name__ == '__main__':
    sys.exit(main())
