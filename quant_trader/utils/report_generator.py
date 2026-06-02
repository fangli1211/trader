"""
报告生成器
生成回测报告、每日报告、持仓报告 - 支持 HTML 可视化
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config.config import Config
import os
import json

# 可视化模块按需导入
try:
    from pyecharts import options as opts
    from pyecharts.charts import Line, Bar, Pie, Gauge, Page
    from pyecharts.globals import ThemeType
    HAS_PYECHARTS = True
except ImportError:
    HAS_PYECHARTS = False


class ReportGenerator:
    """报告生成器 - 支持 HTML 可视化"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
    
    # ==================== 回测报告 ====================
    
    def generate_backtest_report(self, engine, output_path: str = None) -> dict:
        """
        生成回测报告
        :param engine: 回测引擎实例
        :param output_path: 输出路径（默认 ./data/backtest_report.html）
        :return: 报告数据
        """
        performance = engine.get_performance()
        trade_history = engine.get_trade_history()
        nav_history = engine.get_nav_history()
        
        # 生成净值曲线数据
        nav_df = pd.DataFrame(nav_history)
        if not nav_df.empty:
            nav_df['date'] = pd.to_datetime(nav_df['date'])
            nav_df = nav_df.sort_values('date').reset_index(drop=True)
            nav_df['cum_return'] = (nav_df['nav'] - 1) * 100
            
            # 计算回撤
            nav_series = nav_df['nav']
            cummax = nav_series.cummax()
            nav_df['drawdown'] = ((nav_series - cummax) / cummax) * 100
            nav_df['drawdown'] = nav_df['drawdown'].round(2)
        else:
            nav_df = pd.DataFrame()
        
        # 交易统计
        if trade_history:
            trades_df = pd.DataFrame(trade_history)
            sells = trades_df[trades_df['action'] == 'SELL']
            
            # 计算盈亏统计
            winning_trades = 0
            losing_trades = 0
            avg_win = 0
            avg_loss = 0
            profit_factor = 0
            
            if not sells.empty and 'pnl' in sells.columns:
                wins = sells[sells['pnl'] > 0]
                losses = sells[sells['pnl'] <= 0]
                winning_trades = len(wins)
                losing_trades = len(losses)
                avg_win = round(wins['pnl'].mean(), 2) if not wins.empty else 0
                avg_loss = round(losses['pnl'].mean(), 2) if not losses.empty else 0
                
                total_profit = wins['pnl'].sum() if not wins.empty else 0
                total_loss = abs(losses['pnl'].sum()) if not losses.empty else 0
                profit_factor = round(total_profit / total_loss, 2) if total_loss > 0 else 0
            
            report_data = {
                'backtest_period': f"{nav_history[0]['date']} to {nav_history[-1]['date']}" if nav_history else "N/A",
                'total_return': round(performance.get('total_return', 0), 2),
                'annual_return': round(performance.get('annual_return', 0), 2),
                'max_drawdown': round(performance.get('max_drawdown', 0), 2),
                'sharpe_ratio': round(performance.get('sharpe_ratio', 0), 2),
                'win_rate': round(performance.get('win_rate', 0), 2),
                'total_trades': performance.get('total_trades', 0),
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'profit_factor': profit_factor,
                'nav_data': nav_df.to_dict('records') if not nav_df.empty else [],
                'trade_data': trades_df.to_dict('records') if not trades_df.empty else [],
                'nav_df': nav_df,
                'trades_df': trades_df,
            }
        else:
            report_data = {
                'backtest_period': "N/A",
                'total_return': 0,
                'annual_return': 0,
                'max_drawdown': 0,
                'sharpe_ratio': 0,
                'win_rate': 0,
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'avg_win': 0,
                'avg_loss': 0,
                'profit_factor': 0,
                'nav_data': [],
                'trade_data': [],
                'nav_df': pd.DataFrame(),
                'trades_df': pd.DataFrame(),
            }
        
        # 生成可视化报告
        if HAS_PYECHARTS:
            report_path = output_path or './data/backtest_report.html'
            self._generate_backtest_html(report_data, report_path)
        
        return report_data
    
    def _generate_backtest_html(self, report_data: dict, output_path: str):
        """生成回测 HTML 报告"""
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
        
        nav_df = report_data.get('nav_df')
        trades_df = report_data.get('trades_df')
        perf = {
            'total_return': report_data.get('total_return', 0),
            'annual_return': report_data.get('annual_return', 0),
            'max_drawdown': report_data.get('max_drawdown', 0),
            'sharpe_ratio': report_data.get('sharpe_ratio', 0),
            'win_rate': report_data.get('win_rate', 0),
            'total_trades': report_data.get('total_trades', 0),
        }
        
        page = Page(layout=Page.SimplePageLayout)
        
        # 图表1：净值 + 回撤曲线
        if nav_df is not None and not nav_df.empty:
            nav_chart = self._draw_nav_chart(nav_df, perf)
            page.add(nav_chart)
        
        # 图表2：持仓分布饼图
        perf_chart = self._draw_performance_gauge(perf)
        page.add(perf_chart)
        
        # 图表3：交易盈亏分布
        if trades_df is not None and not trades_df.empty:
            pnl_chart = self._draw_pnl_chart(trades_df)
            page.add(pnl_chart)
        
        page.add_js_funcs("var style=document.createElement('style');style.innerHTML='body{background:#0a0e17;color:#c0c8d8;font-family:monospace}';document.head.appendChild(style)")
        page.render(output_path)
        print(f"✅ 回测报告已生成: {output_path}")
    
    def _draw_nav_chart(self, nav_df: pd.DataFrame, perf: dict = None):
        """净值 + 回撤曲线"""
        if perf is None:
            perf = {'total_return': 0, 'max_drawdown': 0}
        
        line = Line(init_opts=opts.InitOpts(width='1200px', height='500px', theme=ThemeType.DARK))
        
        dates = [d.strftime('%Y-%m-%d') for d in nav_df['date']]
        nav_vals = nav_df['nav'].round(4).tolist()
        cum_returns = nav_df['cum_return'].round(2).tolist()
        drawdowns = nav_df['drawdown'].round(2).tolist()
        
        line.add_xaxis(dates)
        line.add_yaxis(
            '单位净值', nav_vals,
            is_smooth=True,
            label_opts=opts.LabelOpts(is_show=False),
            linestyle_opts=opts.LineStyleOpts(width=2, color='#4fc3f7'),
        )
        line.add_yaxis(
            '累计收益(%)', cum_returns,
            is_smooth=True,
            label_opts=opts.LabelOpts(is_show=False),
            linestyle_opts=opts.LineStyleOpts(width=1, color='#66bb6a'),
        )
        line.add_yaxis(
            '回撤(%)', drawdowns,
            is_smooth=True,
            label_opts=opts.LabelOpts(is_show=False),
            areastyle_opts=opts.AreaStyleOpts(opacity=0.3),
            linestyle_opts=opts.LineStyleOpts(width=1, color='#ef5350'),
        )
        
        line.set_global_opts(
            title_opts=opts.TitleOpts(title='回测净值曲线', subtitle=f'总收益{perf.get("total_return",0)}%  最大回撤{perf.get("max_drawdown",0)}%'),
            legend_opts=opts.LegendOpts(pos_top='10px'),
            tooltip_opts=opts.TooltipOpts(trigger='axis'),
            xaxis_opts=opts.AxisOpts(type_='category'),
            yaxis_opts=opts.AxisOpts(
                name='净值/%',
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
        )
        
        # 二次 Y 轴 - 收益和回撤
        line.overlap(
            Line()
            .add_xaxis(dates)
            .add_yaxis('累计收益(%)', cum_returns,
                yaxis_index=1,
                linestyle_opts=opts.LineStyleOpts(width=1, color='#66bb6a'),
            )
            .add_yaxis('回撤(%)', drawdowns,
                yaxis_index=1,
                areastyle_opts=opts.AreaStyleOpts(opacity=0.3),
                linestyle_opts=opts.LineStyleOpts(width=1, color='#ef5350'),
            )
            .set_global_opts(yaxis_opts=opts.AxisOpts(name='收益/回撤 %'))
        )
        
        return line
    
    def _draw_performance_gauge(self, perf: dict):
        """绩效仪表盘"""
        pie = Pie(init_opts=opts.InitOpts(width='1200px', height='400px', theme=ThemeType.DARK))
        
        # 绩效指标卡片
        items = [
            (f"总收益 {perf['total_return']}%", f"{perf['total_return']}%"),
            (f"年化收益 {perf['annual_return']}%", f"{perf['annual_return']}%"),
            (f"最大回撤 {perf['max_drawdown']}%", f"{perf['max_drawdown']}%"),
            (f"夏普比率 {perf['sharpe_ratio']}", f"{perf['sharpe_ratio']}"),
            (f"胜率 {perf['win_rate']}%", f"{perf['win_rate']}%"),
            (f"总交易 {perf['total_trades']}笔", f"{perf['total_trades']}"),
        ]
        
        pie.add(
            '', items,
            radius=['40%', '70%'],
            center=['50%', '55%'],
            label_opts=opts.LabelOpts(
                formatter='{b}: {c}',
                font_size=12,
            ),
        )
        pie.set_global_opts(
            title_opts=opts.TitleOpts(title='绩效指标'),
            legend_opts=opts.LegendOpts(is_show=False),
        )
        
        return pie
    
    def _draw_pnl_chart(self, trades_df: pd.DataFrame):
        """交易盈亏分布"""
        sells = trades_df[trades_df['action'] == 'SELL']
        if sells.empty or 'pnl' not in sells.columns:
            return Line(init_opts=opts.InitOpts(width='1200px', height='400px', theme=ThemeType.DARK))
        
        sorted_pnl = sells['pnl'].sort_values().tolist()
        
        bar = Bar(init_opts=opts.InitOpts(width='1200px', height='400px', theme=ThemeType.DARK))
        bar.add_xaxis([f'#{i+1}' for i in range(min(50, len(sorted_pnl)))])
        xaxis = [f'#{i+1}' for i in range(min(50, len(sorted_pnl)))]
        bar.add_xaxis(xaxis)
        bar.add_yaxis(
            '盈亏',
            [round(p, 2) for p in sorted_pnl[:50]],
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color=lambda params: '#66bb6a' if params.value >= 0 else '#ef5350'
            ),
        )
        bar.set_global_opts(
            title_opts=opts.TitleOpts(title='交易盈亏分布（按排序）'),
            tooltip_opts=opts.TooltipOpts(trigger='axis'),
            xaxis_opts=opts.AxisOpts(
                name='#交易序号',
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            yaxis_opts=opts.AxisOpts(
                name='盈亏(元)',
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            datazoom_opts=[opts.DataZoomOpts()],
        )
        
        return bar
    
    # ==================== 每日报告 ====================
    
    def generate_daily_report(self, engine: object, prices: dict = None) -> dict:
        """生成每日报告"""
        holdings = engine.get_current_holdings(prices) if prices else {}
        nav_history = engine.get_nav_history()
        
        total_assets = engine.cash
        for stock_code, pos in holdings.items():
            total_assets += pos['market_value']
        
        if nav_history and len(nav_history) > 1:
            yesterday_nav = nav_history[-2]['nav']
            today_nav = nav_history[-1]['nav']
            daily_pnl = (today_nav - yesterday_nav) * engine.initial_cash
            daily_pct = (today_nav - yesterday_nav) * 100
        else:
            daily_pnl = 0
            daily_pct = 0
        
        position_details = []
        for stock_code, pos in holdings.items():
            position_details.append({
                'stock_code': stock_code,
                'shares': pos['shares'],
                'cost_price': pos['cost_price'],
                'current_price': pos['current_price'],
                'market_value': round(pos['market_value'], 2),
                'pnl': round(pos['pnl'], 2),
                'pnl_pct': round(pos['pnl_pct'], 2)
            })
        
        report = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_assets': round(total_assets, 2),
            'cash': round(engine.cash, 2),
            'market_value': round(total_assets - engine.cash, 2),
            'daily_pnl': round(daily_pnl, 2),
            'daily_pct': round(daily_pct, 2),
            'positions_count': len(holdings),
            'positions': position_details,
            'nav': nav_history[-1]['nav'] if nav_history else 1.0
        }
        
        return report
    
    def generate_daily_html(self, report: dict, output_path: str = None):
        """生成每日报告 HTML"""
        if not HAS_PYECHARTS:
            return
        
        os.makedirs(os.path.dirname(output_path) if output_path else '.', exist_ok=True)
        path = output_path or './data/daily_report.html'
        
        page = Page(layout=Page.SimplePageLayout)
        
        # 资产概览
        pie = Pie(init_opts=opts.InitOpts(width='800px', height='400px', theme=ThemeType.DARK))
        pie.add(
            '资产构成',
            [
                ('现金', report['cash']),
                ('持仓市值', report['market_value']),
            ],
            radius=['40%', '70%'],
            label_opts=opts.LabelOpts(formatter='{b}: {c}元'),
        )
        pie.set_global_opts(title_opts=opts.TitleOpts(title='资产概览'))
        page.add(pie)
        
        # 持仓盈亏
        if report['positions']:
            positions = report['positions']
            pnl_vals = [p['pnl_pct'] for p in positions]
            pnl_names = [p['stock_code'] for p in positions]
            
            bar = Bar(init_opts=opts.InitOpts(width='800px', height='400px', theme=ThemeType.DARK))
            bar.add_xaxis(pnl_names)
            bar.add_yaxis(
                '盈亏%', pnl_vals,
                label_opts=opts.LabelOpts(is_show=False),
                itemstyle_opts=opts.ItemStyleOpts(
                    color=lambda params: '#66bb6a' if params.value >= 0 else '#ef5350'
                ),
            )
            bar.set_global_opts(
                title_opts=opts.TitleOpts(title='持仓盈亏'),
                tooltip_opts=opts.TooltipOpts(trigger='axis'),
            )
            page.add(bar)
        
        # 绩效指标
        metrics = [
            (f'总资产', f'{report["total_assets"]:.0f}元'),
            (f'今日盈亏', f'{report["daily_pct"]:.2f}%'),
            (f'持仓数量', f'{report["positions_count"]}只'),
        ]
        
        pie2 = Pie(init_opts=opts.InitOpts(width='800px', height='300px', theme=ThemeType.DARK))
        pie2.add('', metrics, radius=['30%', '60%'])
        pie2.set_global_opts(title_opts=opts.TitleOpts(title='今日指标'))
        page.add(pie2)
        
        page.render(path)
        print(f"✅ 每日报告已生成: {path}")
    
    # ==================== 持仓报告 ====================
    
    def generate_position_report(self, engine: object, prices: dict = None) -> dict:
        """生成持仓报告"""
        holdings = engine.get_current_holdings(prices) if prices else {}
        
        total_market_value = sum(pos['market_value'] for pos in holdings.values())
        total_cost = sum(pos['shares'] * pos['cost_price'] for pos in holdings.values())
        total_pnl = total_market_value - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0
        
        sorted_positions = sorted(
            holdings.items(),
            key=lambda x: x[1]['pnl'],
            reverse=True
        )
        
        report = {
            'date': datetime.now().strftime('%Y-%m-%d'),
            'total_assets': engine.cash + total_market_value,
            'cash': engine.cash,
            'total_market_value': round(total_market_value, 2),
            'total_cost': round(total_cost, 2),
            'total_pnl': round(total_pnl, 2),
            'total_pnl_pct': round(total_pnl_pct, 2),
            'positions_count': len(holdings),
            'positions': [
                {
                    'stock_code': code,
                    'shares': pos['shares'],
                    'cost_price': pos['cost_price'],
                    'current_price': pos['current_price'],
                    'market_value': round(pos['market_value'], 2),
                    'pnl': round(pos['pnl'], 2),
                    'pnl_pct': round(pos['pnl_pct'], 2)
                }
                for code, pos in sorted_positions
            ]
        }
        
        return report
    
    def generate_position_html(self, report: dict, output_path: str = None):
        """生成持仓报告 HTML"""
        if not HAS_PYECHARTS:
            return
        
        os.makedirs(os.path.dirname(output_path) if output_path else '.', exist_ok=True)
        path = output_path or './data/position_report.html'
        
        page = Page(layout=Page.SimplePageLayout)
        
        # 持仓盈亏柱状图
        if report['positions']:
            bar = Bar(init_opts=opts.InitOpts(width='1200px', height='500px', theme=ThemeType.DARK))
            pnl_vals = [p['pnl_pct'] for p in report['positions']]
            pnl_names = [p['stock_code'] for p in report['positions']]
            
            bar.add_xaxis(pnl_names)
            bar.add_yaxis(
                '盈亏%', pnl_vals,
                label_opts=opts.LabelOpts(is_show=False),
                itemstyle_opts=opts.ItemStyleOpts(
                    color=lambda params: '#66bb6a' if params.value >= 0 else '#ef5350'
                ),
            )
            bar.set_global_opts(
                title_opts=opts.TitleOpts(title='持仓盈亏分布'),
                tooltip_opts=opts.TooltipOpts(trigger='axis'),
            )
            page.add(bar)
        
        # 持仓市值占比
        if report['positions']:
            pie = Pie(init_opts=opts.InitOpts(width='1200px', height='400px', theme=ThemeType.DARK))
            pie.add(
                '持仓占比',
                [(p['stock_code'], p['market_value']) for p in report['positions']],
                radius=['40%', '70%'],
                label_opts=opts.LabelOpts(formatter='{b}: {c}元'),
            )
            pie.set_global_opts(title_opts=opts.TitleOpts(title='持仓市值占比'))
            page.add(pie)
        
        # 绩效指标
        metrics = [
            (f'总资产', f'{report["total_assets"]:.0f}元'),
            (f'持仓市值', f'{report["total_market_value"]:.0f}元'),
            (f'总盈亏', f'{report["total_pnl_pct"]:.2f}%'),
            (f'持仓数量', f'{report["positions_count"]}只'),
        ]
        
        pie2 = Pie(init_opts=opts.InitOpts(width='1200px', height='300px', theme=ThemeType.DARK))
        pie2.add('', metrics, radius=['30%', '60%'])
        pie2.set_global_opts(title_opts=opts.TitleOpts(title='关键指标'))
        page.add(pie2)
        
        page.render(path)
        print(f"✅ 持仓报告已生成: {path}")


# 便捷函数
def backtest_report_html(engine, output_path=None):
    """快捷函数：生成回测 HTML 报告"""
    gen = ReportGenerator()
    return gen.generate_backtest_report(engine, output_path)


def daily_report_html(engine, prices=None, output_path=None):
    """快捷函数：生成每日 HTML 报告"""
    gen = ReportGenerator()
    report = gen.generate_daily_report(engine, prices)
    gen.generate_daily_html(report, output_path)
    return report


def position_report_html(engine, prices=None, output_path=None):
    """快捷函数：生成持仓 HTML 报告"""
    gen = ReportGenerator()
    report = gen.generate_position_report(engine, prices)
    gen.generate_position_html(report, output_path)
    return report


if __name__ == "__main__":
    print("=== 报告生成器测试 ===")
    print(f"Pyecharts: {'✅' if HAS_PYECHARTS else '❌ 未安装'}")
    if HAS_PYECHARTS:
        print("可视化功能: ✅ 可用")
    else:
        print("可视化功能: ❌ 需要安装 pyecharts")
        print("安装命令: pip install pyecharts")
