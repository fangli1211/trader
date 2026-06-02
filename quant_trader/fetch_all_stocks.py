"""
全 A 股列表抓取 - 分页版
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests

# 禁用系统代理
session = requests.Session()
session.trust_env = False
session.proxies = {'http': None, 'https': None}
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Referer': 'https://quote.eastmoney.com/',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9',
})

print("=== 抓取全 A 股列表（分页）===")
all_stocks = []
page = 1
while True:
    r = session.get('https://push2.eastmoney.com/api/qt/clist/get', params={
        'pn': page, 'pz': 100, 'po': 1, 'np': 1,
        'fltt': 2, 'invt': 2, 'fid': 'f12',
        'fs': 'm:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048',
        'fields': 'f12,f14,f2,f3,f20',
    }, timeout=15)
    d = r.json()
    data = d.get('data', {})
    total = data.get('total', 0)
    diff = data.get('diff', [])
    if not diff:
        break
    for it in diff:
        all_stocks.append({
            'code': it.get('f12'),
            'name': it.get('f14'),
            'price': it.get('f2'),
            'pct_change': it.get('f3'),
            'market_cap_mil': it.get('f20'),  # 总市值（万）
        })
    print(f"  page {page}: 累计 {len(all_stocks)}/{total}")
    if len(all_stocks) >= total:
        break
    page += 1
    time.sleep(0.2)

# 分类：沪市 / 深市 / 北交所
sh_count = sum(1 for s in all_stocks if s['code'] and (s['code'].startswith('6') or s['code'].startswith('9')))
sz_count = sum(1 for s in all_stocks if s['code'] and (s['code'].startswith('0') or s['code'].startswith('3')))
bj_count = sum(1 for s in all_stocks if s['code'] and s['code'].startswith('8'))

# 按涨幅排序
all_stocks.sort(key=lambda x: -(x['pct_change'] or 0))

# 涨幅前 10
top_gainers = [{'code': s['code'], 'name': s['name'], 'price': s['price'], 'pct_change': s['pct_change']}
               for s in all_stocks[:10] if s['pct_change'] is not None]
# 跌幅前 10
top_losers = [{'code': s['code'], 'name': s['name'], 'price': s['price'], 'pct_change': s['pct_change']}
              for s in all_stocks[-10:] if s['pct_change'] is not None]
top_losers.reverse()

# 输出
out = {
    'as_of': time.strftime('%Y-%m-%d %H:%M:%S'),
    'total': len(all_stocks),
    'sh_count': sh_count, 'sz_count': sz_count, 'bj_count': bj_count,
    'top_gainers': top_gainers,
    'top_losers': top_losers,
    'sample_stocks': all_stocks[:200],  # 留 200 条做列表展示
}
out_path = os.path.join(os.path.dirname(__file__), 'web', 'all_stocks.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\n✅ 抓取完成: {len(all_stocks)} 只, 已存 {out_path}")
print(f"   沪市 {sh_count} / 深市 {sz_count} / 北交所 {bj_count}")
print(f"   涨幅 TOP3: {[(s['code'], s['name'], s['pct_change']) for s in top_gainers[:3]]}")
