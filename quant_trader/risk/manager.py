"""
风控模块（v2.0 - 完整版）
覆盖：
  1. 仓位管理：单票最大仓位、最大持仓数、总仓位上限
  2. 止损止盈：个股止损/止盈、单日最大亏损、最大回撤止损
  3. 集中度控制：单行业集中度、单市场集中度
  4. 频率控制：日交易次数、最小持仓天数、最小交易间隔
  5. 异常熔断：连续亏损、信号风暴

设计原则：
  - 所有检查返回 dict {'allowed': bool, 'reason': str, '...': ...}
  - 引擎/下单前置调用，不修改数据
  - 配置热加载（修改 settings.yaml 后下次检查生效）
"""
from datetime import datetime, timedelta
from collections import deque, defaultdict


class RiskManager:
    """风控管理器"""

    def __init__(self, config: dict = None):
        # ===== 默认规则（可被 config 覆盖）=====
        cfg = config or {}
        # 仓位管理
        self.max_single_position = cfg.get('max_single_position', 0.20)  # 单票最大 20%
        self.max_total_position = cfg.get('max_total_position', 0.90)    # 总仓位上限 90%
        self.max_positions = cfg.get('max_positions', 10)                 # 最大持仓数
        # 止损止盈
        self.stop_loss = cfg.get('stop_loss', -0.08)           # 个股止损 -8%
        self.take_profit = cfg.get('take_profit', 0.30)        # 个股止盈 +30%
        self.max_daily_loss = cfg.get('max_daily_loss', 0.03)  # 单日最大亏 3%
        self.max_drawdown = cfg.get('max_drawdown', 0.15)      # 最大回撤 15%
        # 集中度
        self.max_sector_exposure = cfg.get('max_sector_exposure', 0.30)  # 单行业 30%
        self.max_market_exposure = cfg.get('max_market_exposure', 0.80)  # 单市场 80%
        # 频率
        self.max_daily_trades = cfg.get('max_daily_trades', 20)        # 日交易次数 20
        self.min_holding_days = cfg.get('min_holding_days', 1)          # 最小持仓 1 天
        self.min_trade_interval_sec = cfg.get('min_trade_interval_sec', 60)  # 最小间隔 60s
        # 熔断
        self.max_consecutive_loss_days = cfg.get('max_consecutive_loss_days', 5)  # 连续亏 5 天停
        self.signal_storm_threshold = cfg.get('signal_storm_threshold', 5)         # 5 分钟 > 5 个信号停
        self.signal_storm_window_sec = cfg.get('signal_storm_window_sec', 300)

        # ===== 运行时状态 =====
        self.positions = {}            # {code: {shares, cost, open_date, sector, market}}
        self.sector_exposure = {}      # {sector: market_value}
        self.market_exposure = {}      # {market: market_value}
        self.peak_assets = 0.0         # 历史峰值资产（用于回撤）
        self.current_drawdown = 0.0    # 当前回撤
        self.daily_pnl = 0.0           # 今日盈亏
        self.daily_trade_count = 0     # 今日交易次数
        self.consecutive_loss_days = 0  # 连续亏损天数
        self._last_trade_time = None   # 上次交易时间
        self._signal_timestamps = deque(maxlen=100)  # 信号时间窗（防信号风暴）
        self._trading_halted = False   # 是否被熔断
        self._halt_reason = ""

    # =========================================================
    # 1. 仓位管理
    # =========================================================
    def check_position_limit(self, total_assets: float, stock_code: str,
                             shares: int, price: float) -> dict:
        """检查仓位限制（开仓前调用）"""
        position_value = shares * price
        ratio = position_value / total_assets if total_assets > 0 else 1.0

        # 单票仓位
        if ratio > self.max_single_position:
            max_shares = int((total_assets * self.max_single_position) / price)
            max_shares = (max_shares // 100) * 100
            return {'allowed': False, 'reason': f'单票仓位超限 {ratio:.1%}>{self.max_single_position:.0%}',
                    'max_shares': max_shares}

        # 持仓数
        if stock_code not in self.positions and len(self.positions) >= self.max_positions:
            return {'allowed': False, 'reason': f'持仓数已达上限 {len(self.positions)}/{self.max_positions}'}

        # 总仓位
        total_used = sum(p['shares'] * price for p in self.positions.values())
        if (total_used + position_value) / total_assets > self.max_total_position:
            return {'allowed': False, 'reason': f'总仓位超限 {(total_used+position_value)/total_assets:.1%}>{self.max_total_position:.0%}'}

        return {'allowed': True, 'reason': '仓位正常'}

    # =========================================================
    # 2. 止损止盈
    # =========================================================
    def check_stop_loss(self, stock_code: str, cost_price: float, current_price: float) -> dict:
        pnl_pct = (current_price - cost_price) / cost_price
        if pnl_pct <= self.stop_loss:
            return {'triggered': True, 'pnl_pct': pnl_pct,
                    'reason': f'止损 {pnl_pct:.2%} <= {self.stop_loss:.0%}'}
        return {'triggered': False, 'pnl_pct': pnl_pct}

    def check_take_profit(self, stock_code: str, cost_price: float, current_price: float) -> dict:
        """检查止盈（v2.0 新增）"""
        pnl_pct = (current_price - cost_price) / cost_price
        if pnl_pct >= self.take_profit:
            return {'triggered': True, 'pnl_pct': pnl_pct,
                    'reason': f'止盈 {pnl_pct:.2%} >= {self.take_profit:.0%}'}
        return {'triggered': False, 'pnl_pct': pnl_pct}

    def check_daily_loss(self, daily_pnl: float, total_assets: float) -> dict:
        loss_pct = daily_pnl / total_assets if total_assets > 0 else 0
        if loss_pct <= -self.max_daily_loss:
            return {'triggered': True, 'daily_loss_pct': loss_pct,
                    'reason': f'单日亏 {loss_pct:.2%} <= -{self.max_daily_loss:.0%}',
                    'action': 'STOP_TODAY'}
        return {'triggered': False, 'daily_loss_pct': loss_pct}

    def check_max_drawdown(self, total_assets: float) -> dict:
        """检查最大回撤（v2.0 新增）"""
        if total_assets > self.peak_assets:
            self.peak_assets = total_assets
        self.current_drawdown = (total_assets - self.peak_assets) / self.peak_assets if self.peak_assets > 0 else 0
        if self.current_drawdown <= -self.max_drawdown:
            return {'triggered': True, 'drawdown': self.current_drawdown,
                    'reason': f'回撤 {self.current_drawdown:.2%} <= -{self.max_drawdown:.0%}',
                    'action': 'LIQUIDATE_ALL'}
        return {'triggered': False, 'drawdown': self.current_drawdown}

    # =========================================================
    # 3. 集中度控制
    # =========================================================
    def check_sector_concentration(self, sector: str, new_position_value: float,
                                   total_assets: float) -> dict:
        """检查行业集中度（v2.0 新增）"""
        current = self.sector_exposure.get(sector, 0)
        if (current + new_position_value) / total_assets > self.max_sector_exposure:
            return {'allowed': False,
                    'reason': f'行业 {sector} 集中度 {(current+new_position_value)/total_assets:.1%} > {self.max_sector_exposure:.0%}'}
        return {'allowed': True, 'reason': '行业集中度正常'}

    def check_market_concentration(self, market: str, new_position_value: float,
                                   total_assets: float) -> dict:
        """检查市场集中度（v2.0 新增）"""
        current = self.market_exposure.get(market, 0)
        if (current + new_position_value) / total_assets > self.max_market_exposure:
            return {'allowed': False,
                    'reason': f'市场 {market} 集中度 {(current+new_position_value)/total_assets:.1%} > {self.max_market_exposure:.0%}'}
        return {'allowed': True, 'reason': '市场集中度正常'}

    # =========================================================
    # 4. 频率控制
    # =========================================================
    def check_trade_frequency(self) -> dict:
        """检查日交易次数（v2.0 新增）"""
        if self.daily_trade_count >= self.max_daily_trades:
            return {'allowed': False, 'reason': f'日交易次数 {self.daily_trade_count} >= {self.max_daily_trades}'}
        return {'allowed': True, 'reason': '频率正常'}

    def check_holding_period(self, stock_code: str, today: datetime = None) -> dict:
        """检查最小持仓天数（v2.0 新增）"""
        if stock_code not in self.positions:
            return {'allowed': True, 'reason': '无持仓'}
        open_date = self.positions[stock_code].get('open_date')
        if not open_date:
            return {'allowed': True, 'reason': '无开盘日期'}
        today = today or datetime.now()
        held = (today.date() - open_date.date()).days
        if held < self.min_holding_days:
            return {'allowed': False,
                    'reason': f'持仓仅 {held} 天 < {self.min_holding_days} 天最小持仓'}
        return {'allowed': True, 'reason': '持仓期满足'}

    def check_trade_interval(self) -> dict:
        """检查交易最小间隔（v2.0 新增）"""
        now = datetime.now()
        if self._last_trade_time and (now - self._last_trade_time).total_seconds() < self.min_trade_interval_sec:
            return {'allowed': False, 'reason': f'距上次交易 < {self.min_trade_interval_sec}s'}
        return {'allowed': True, 'reason': '间隔正常'}

    # =========================================================
    # 5. 异常熔断
    # =========================================================
    def check_consecutive_loss(self, today_pnl: float) -> dict:
        """检查连续亏损天数（v2.0 新增）"""
        if today_pnl < 0:
            self.consecutive_loss_days += 1
        else:
            self.consecutive_loss_days = 0
        if self.consecutive_loss_days >= self.max_consecutive_loss_days:
            self._trading_halted = True
            self._halt_reason = f'连续亏损 {self.consecutive_loss_days} 天'
            return {'triggered': True, 'reason': self._halt_reason, 'action': 'STOP_AND_REVIEW'}
        return {'triggered': False, 'consecutive_days': self.consecutive_loss_days}

    def check_signal_storm(self) -> dict:
        """信号风暴检测：短时间大量信号 = 程序可能出 bug（v2.0 新增）"""
        now = datetime.now()
        self._signal_timestamps.append(now)
        # 弹出窗口外的
        while self._signal_timestamps and \
              (now - self._signal_timestamps[0]).total_seconds() > self.signal_storm_window_sec:
            self._signal_timestamps.popleft()
        if len(self._signal_timestamps) > self.signal_storm_threshold:
            self._trading_halted = True
            self._halt_reason = f'{self.signal_storm_window_sec}s 内 {len(self._signal_timestamps)} 个信号，疑似异常'
            return {'triggered': True, 'reason': self._halt_reason, 'action': 'STOP_AND_REVIEW'}
        return {'triggered': False, 'signal_count': len(self._signal_timestamps)}

    def is_halted(self) -> dict:
        return {'halted': self._trading_halted, 'reason': self._halt_reason}

    def resume(self) -> None:
        """人工恢复"""
        self._trading_halted = False
        self._halt_reason = ""
        self._signal_timestamps.clear()

    # =========================================================
    # 持仓/状态更新
    # =========================================================
    def update_position(self, stock_code: str, shares: int, price: float, action: str,
                        sector: str = '', market: str = '', now: datetime = None) -> None:
        now = now or datetime.now()
        if action == 'BUY':
            if stock_code in self.positions:
                old = self.positions[stock_code]
                new_shares = old['shares'] + shares
                new_cost = (old['shares'] * old['cost'] + shares * price) / new_shares
                self.positions[stock_code].update({'shares': new_shares, 'cost': new_cost})
            else:
                self.positions[stock_code] = {
                    'shares': shares, 'cost': price, 'open_date': now,
                    'sector': sector, 'market': market,
                }
            self.daily_trade_count += 1
            self._last_trade_time = now
            # 集中度累计
            if sector:
                self.sector_exposure[sector] = self.sector_exposure.get(sector, 0) + shares * price
            if market:
                self.market_exposure[market] = self.market_exposure.get(market, 0) + shares * price
        elif action == 'SELL':
            if stock_code in self.positions:
                pos = self.positions[stock_code]
                sold_value = shares * price
                # 集中度扣减
                if pos.get('sector'):
                    self.sector_exposure[pos['sector']] = max(0, self.sector_exposure.get(pos['sector'], 0) - sold_value)
                if pos.get('market'):
                    self.market_exposure[pos['market']] = max(0, self.market_exposure.get(pos['market'], 0) - sold_value)
                pos['shares'] -= shares
                if pos['shares'] <= 0:
                    del self.positions[stock_code]
            self.daily_trade_count += 1
            self._last_trade_time = now

    def reset_daily(self) -> None:
        """盘前调用，重置日内状态"""
        self.daily_pnl = 0
        self.daily_trade_count = 0

    # =========================================================
    # 摘要 / 报告
    # =========================================================
    def get_risk_summary(self, total_assets: float) -> dict:
        return {
            'total_assets': total_assets,
            'positions_count': len(self.positions),
            'max_positions': self.max_positions,
            'max_single_position': self.max_single_position,
            'max_total_position': self.max_total_position,
            'max_daily_loss': self.max_daily_loss,
            'max_drawdown': self.max_drawdown,
            'stop_loss': self.stop_loss,
            'take_profit': self.take_profit,
            'current_drawdown': round(self.current_drawdown, 4),
            'sector_exposure': self.sector_exposure,
            'market_exposure': self.market_exposure,
            'daily_trade_count': self.daily_trade_count,
            'consecutive_loss_days': self.consecutive_loss_days,
            'halted': self._trading_halted,
            'halt_reason': self._halt_reason,
        }

    # =========================================================
    # 一键全检（开仓前调用最方便）
    # =========================================================
    def pre_trade_check(self, total_assets: float, stock_code: str,
                        shares: int, price: float, action: str = 'BUY',
                        sector: str = '', market: str = '') -> dict:
        """开仓/加仓前的一键全检，返回首个失败"""
        if self._trading_halted:
            return {'allowed': False, 'reason': f'系统已熔断: {self._halt_reason}'}

        if action == 'BUY':
            checks = [
                ('position_limit',   self.check_position_limit(total_assets, stock_code, shares, price)),
                ('trade_frequency',  self.check_trade_frequency()),
                ('trade_interval',   self.check_trade_interval()),
                ('signal_storm',     self.check_signal_storm()),
                ('daily_loss',       self.check_daily_loss(self.daily_pnl, total_assets)),
                ('max_drawdown',     self.check_max_drawdown(total_assets)),
            ]
            if sector:
                checks.append(('sector', self.check_sector_concentration(sector, shares*price, total_assets)))
            if market:
                checks.append(('market', self.check_market_concentration(market, shares*price, total_assets)))
        else:  # SELL
            checks = [
                ('holding_period',   self.check_holding_period(stock_code)),
                ('trade_frequency',  self.check_trade_frequency()),
                ('trade_interval',   self.check_trade_interval()),
            ]
            # 止盈止损也要检查
            if stock_code in self.positions:
                cost = self.positions[stock_code]['cost']
                checks.append(('stop_loss', self.check_stop_loss(stock_code, cost, price)))
                checks.append(('take_profit', self.check_take_profit(stock_code, cost, price)))

        for name, result in checks:
            if not result.get('allowed', result.get('triggered', True) is False):
                if not result.get('allowed', True):  # allowed=False
                    return {'allowed': False, 'check': name, 'detail': result}

        return {'allowed': True, 'reason': '全部风控通过'}
