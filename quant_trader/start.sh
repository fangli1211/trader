#!/bin/bash
cd "$(dirname "$0")"

echo "========================================"
echo "   Quant Trader 量化交易系统"
echo "========================================"

# 确保目录存在
mkdir -p ./data ./logs

# 生成示例报告
echo "[1/2] 生成示例报告..."
python3 -c "
import sys, os
sys.path.insert(0, '.')
os.makedirs('./data', exist_ok=True)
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
print('✅ 示例报告已生成')
"

echo "[2/2] 启动本地服务..."
echo ""
echo "========================================"
echo "   🚀 服务已启动"
echo "   📊 访问地址: http://localhost:8080"
echo "   📁 报告目录: ./data/"
echo "   🔒 按 Ctrl+C 停止"
echo "========================================"
echo ""

python3 serve.py
