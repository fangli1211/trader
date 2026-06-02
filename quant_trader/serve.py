"""
Quant Trader Web 服务
启动后访问 http://localhost:8080 查看报告
"""
import http.server
import socketserver
import os
import json
import threading
from datetime import datetime

PORT = 8080
REPORT_DIR = './data'

# 生成示例报告
def generate_demo_reports():
    os.makedirs(REPORT_DIR, exist_ok=True)
    
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from utils.report_generator import ReportGenerator

    class MockEngine:
        def __init__(self):
            self.cash = 900000
            self.initial_cash = 1000000
        def get_performance(self):
            return {'total_return': 15.8, 'annual_return': 12.3, 'max_drawdown': -8.5, 'sharpe_ratio': 1.45, 'win_rate': 62.0, 'total_trades': 48}
        def get_trade_history(self):
            trades = []
            for i in range(24):
                trades.append({'date': f'2024-{(i*2)%12+1:02d}-15', 'action': 'BUY', 'stock_code': '600519', 'price': 1400+i*10, 'shares': 100})
                trades.append({'date': f'2024-{(i*2+1)%12+1:02d}-20', 'action': 'SELL', 'stock_code': '600519', 'price': 1450+i*15, 'shares': 100, 'pnl': 5000+i*500})
            return trades
        def get_nav_history(self):
            return [{'date': f'2024-{m:02d}-01', 'nav': 1.0 + i*0.03} for i, m in enumerate(range(1, 13))]
        def get_current_holdings(self, prices=None):
            return {
                '600519': {'shares': 200, 'cost_price': 1450.0, 'current_price': 1580.0, 'market_value': 316000.0, 'pnl': 26000.0, 'pnl_pct': 8.97},
                '000858': {'shares': 100, 'cost_price': 85.0, 'current_price': 92.0, 'market_value': 9200.0, 'pnl': 700.0, 'pnl_pct': 8.24}
            }

    gen = ReportGenerator()
    engine = MockEngine()

    gen.generate_backtest_report(engine, './data/backtest_report.html')
    daily = gen.generate_daily_report(engine)
    gen.generate_daily_html(daily, './data/daily_report.html')
    pos = gen.generate_position_report(engine)
    gen.generate_position_html(pos, './data/position_report.html')
    print("✅ 示例报告已生成")

import sys
generate_demo_reports()

# 启动 HTTP 服务
os.chdir(os.path.dirname(os.path.abspath(__file__)))

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Quant Trader</title>
<style>
body {{ background: #0a0e17; color: #c0c8d8; font-family: -apple-system, sans-serif; margin: 0; padding: 30px; }}
h1 {{ color: #4fc3f7; border-bottom: 2px solid #4fc3f7; padding-bottom: 10px; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; margin: 20px 0; }}
.card {{ background: #1a1e2e; border-radius: 8px; padding: 20px; border: 1px solid #2a2e3e; }}
.card h3 {{ color: #4fc3f7; margin-top: 0; }}
.card a {{ display: inline-block; background: #1976d2; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; }}
.card a:hover {{ background: #1565c0; }}
.info {{ color: #66bb6a; font-size: 14px; margin: 10px 0; }}
</style></head><body>
<h1>📊 Quant Trader 控制面板</h1>
<p class="info">时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 端口: {PORT}</p>
<div class="grid">
<div class="card"><h3>📈 回测报告</h3><p>净值曲线、回撤分析、交易统计</p><a href="/data/backtest_report.html" target="_blank">打开报告</a></div>
<div class="card"><h3>📋 每日报告</h3><p>每日资产、盈亏分析</p><a href="/data/daily_report.html" target="_blank">打开报告</a></div>
<div class="card"><h3>💼 持仓报告</h3><p>持仓明细、盈亏分布</p><a href="/data/position_report.html" target="_blank">打开报告</a></div>
</div>
<h2>🚀 运行回测</h2>
<pre style="background:#1a1e2e;padding:15px;border-radius:6px;">python main_backtest.py --strategy ma_cross --days 365</pre>
<h2>📁 报告文件</h2>
<ul>
'''
            if os.path.exists(REPORT_DIR):
                for f in sorted(os.listdir(REPORT_DIR)):
                    if f.endswith('.html'):
                        size = os.path.getsize(os.path.join(REPORT_DIR, f))
                        html += f'<li><a href="/data/{f}" target="_blank">{f}</a> ({size:,} bytes)</li>\n'
            html += '</ul></body></html>'
            self.wfile.write(html.encode('utf-8'))
        else:
            super().do_GET()

print(f"🚀 Quant Trader 服务已启动")
print(f"📊 访问地址: http://localhost:{PORT}")
print(f"📁 报告目录: {REPORT_DIR}")
print("按 Ctrl+C 停止服务")

socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()
