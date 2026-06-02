# 📊 Quant Trader — 本地量化交易系统

## 项目结构
```
quant_trader/
├── config/
│   ├── settings.yaml          # 全局配置
│   └── strategies.yaml        # 策略参数
├── data/
│   ├── fetcher.py             # 数据获取（akshare / yfinance）
│   └── manager.py             # 数据管理
├── strategies/
│   ├── base.py                # 策略基类
│   ├── ma_cross.py            # 均线交叉策略
│   ├── momentum.py            # 动量策略
│   ├── mean_reversion.py      # 均值回归策略
│   └── multi_factor.py        # 多因子策略
├── backtest/
│   ├── engine.py              # 回测引擎
│   └── analyzer.py            # 回测分析
├── execution/
│   ├── signal.py              # 信号生成
│   └── broker.py              # 下单执行（easytrader / 模拟）
├── risk/
│   └── manager.py             # 风控模块
├── utils/
│   └── logger.py              # 日志
├── main_backtest.py           # 回测入口
├── main_live.py               # 实盘入口
├── requirements.txt
└── README.md
```

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 回测
```bash
python main_backtest.py
```

### 3. 实盘
```bash
python main_live.py
```

## 策略说明

| 策略 | 原理 | 适用场景 |
|------|------|----------|
| 均线交叉 | 金叉买入/死叉卖出 | 趋势行情 |
| 动量策略 | 动量排序 + 持有 | 强趋势 |
| 均值回归 | RSI超买超卖 | 震荡行情 |
| 多因子 | 价值+动量+质量 | 中长期 |

## 风控规则
- 单票最大仓位 20%
- 单日最大亏损 3%
- 个股止损线 -8%
- 板块集中度 ≤ 30%
