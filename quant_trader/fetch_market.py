"""
全 A 股列表 + 实时行情 (akshare 拉列表 + 腾讯批量拉行情)
"""
import sys, os, json, time, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

for p in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(p, None)

import akshare as ak
import requests
import pandas as pd

# 禁用代理
session = requests.Session()
session.trust_env = False
session.proxies = {'http': None, 'https': None}
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Referer': 'https://finance.sina.com.cn/',
})

print("=== 1. 抓取全 A 股代码列表 (akshare) ===")
code_df = ak.stock_info_a_code_name()
print(f"  列表 {len(code_df)} 条")

# 给每条加市场前缀
def add_prefix(row):
    code = str(row['code'])
    if code.startswith(('600', '601', '603', '605', '688', '689')):
        return f"sh{code}"
    elif code.startswith(('000', '001', '002', '003', '300', '301')):
        return f"sz{code}"
    elif code.startswith(('8', '9')) and len(code) == 6:
        return f"bj{code}"
    return f"sh{code}"
code_df['full_code'] = code_df.apply(add_prefix, axis=1)
print(f"  沪A/深A/北交所 已分组")

# 2. 用腾讯批量拉行情
print("\n=== 2. 批量拉实时行情 (腾讯接口, 50 只/批) ===")
stocks_out = []
batch_size = 50
codes = code_df['full_code'].tolist()
total = len(codes)

for i in range(0, total, batch_size):
    batch = codes[i:i+batch_size]
    url = "https://qt.gtimg.cn/q=" + ",".join(batch)
    try:
        r = session.get(url, timeout=10)
        for line in r.text.strip().split('\n'):
            # 格式: v_sh600519="1~贵州茅台~600519~1307.22~1309.60~..."
            m = re.match(r'v_(\w+)="([^"]+)"', line)
            if not m: continue
            code, payload = m.groups()
            parts = payload.split('~')
            if len(parts) < 35: continue
            try:
                name = parts[1]
                price = float(parts[3] or 0)
                prev_close = float(parts[4] or 0)
                open_p = float(parts[5] or 0)
                volume = float(parts[6] or 0)
                amount = float(parts[37] or 0) if len(parts) > 37 else 0
                high = float(parts[33] or 0) if len(parts) > 33 else 0
                low = float(parts[34] or 0) if len(parts) > 34 else 0
                change = price - prev_close
                pct_change = (change / prev_close * 100) if prev_close else 0
                market = '沪A' if code.startswith('sh') else ('深A' if code.startswith('sz') else '北交所')
                short_code = code[2:]
                stocks_out.append({
                    'code': short_code, 'name': name, 'market': market,
                    'price': price, 'pct_change': round(pct_change, 2),
                    'change': round(change, 2), 'volume': volume, 'amount': amount,
                    'high': high, 'low': low,
                })
            except (ValueError, IndexError):
                pass
    except Exception as e:
        print(f"  batch {i} 失败: {e}")
    if (i // batch_size) % 10 == 0:
        print(f"  进度: {i+batch_size}/{total}, 成功 {len(stocks_out)}")

print(f"\n  共成功 {len(stocks_out)} 只")

# 3. 排行
df = pd.DataFrame(stocks_out)
df = df[df['price'] > 0]
rising = (df['pct_change'] > 0).sum()
falling = (df['pct_change'] < 0).sum()
flat = len(df) - rising - falling

top_gainers = df.nlargest(10, 'pct_change')[['code','name','price','pct_change','change']].to_dict('records')
top_losers = df.nsmallest(10, 'pct_change')[['code','name','price','pct_change','change']].to_dict('records')
top_amount = df.nlargest(10, 'amount')[['code','name','price','pct_change','amount']].to_dict('records')

# 4. 输出
out = {
    'as_of': time.strftime('%Y-%m-%d %H:%M:%S'),
    'total': len(df),
    'sh_count': int((df['market']=='沪A').sum()),
    'sz_count': int((df['market']=='深A').sum()),
    'bj_count': int((df['market']=='北交所').sum()),
    'rising': int(rising), 'falling': int(falling), 'flat': int(flat),
    'top_gainers': top_gainers,
    'top_losers': top_losers,
    'top_amount': top_amount,
    'stocks': df.to_dict('records'),
}
out_path = os.path.join(os.path.dirname(__file__), 'web', 'market.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False)
print(f"\n✅ 已存: {out_path} ({len(out_path) and os.path.getsize(out_path)//1024} KB)")
print(f"   涨 {rising} / 跌 {falling} / 平 {flat}")
print(f"   涨幅TOP3: {[(g['code'], g['name'], g['pct_change']) for g in top_gainers[:3]]}")
