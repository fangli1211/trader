# Quant Trader 使用指南 (v2.0)

> 适用版本：2026-06-02
> 目标用户：quant_trader 项目所有者（大爷）

## 一、快速访问

**Web 控制台**（推荐浏览器 Chrome 打开）：
```
http://127.0.0.1:8765/
```

9 个页面：
| 页面 | URL | 用途 |
|------|-----|------|
| 🏠 主页 | `index.html` | 功能导航 |
| 📈 仪表盘 | `dashboard.html` | 真实数据总览 |
| 📊 回测报告 | `backtest_report.html` | 详细回测 |
| ⚙️ 策略管理 | `strategy.html` | 5 个策略 + 参数 |
| 🔬 多策略对比 | `compare.html` | 5 策略 PK |
| 🎯 选股研判 | `selection.html` | 框架版 |
| 💾 数据中心 | `data.html` | 5524 只全 A 股 |
| 📊 稳定性测试 | `stability.html` | 多窗口回测 |
| 🛡️ 风控驾驶舱 | `risk_monitor.html` | 12 条规则 + 持仓 + 模拟预检 |
| 🌅 今日早盘 | `morning/<日期>.html` | 4 只推荐 |

**启动命令**（web 服务在 8765 端口）：
```bash
cd ~/.openclaw/workspace/quant_trader/web
python3 -m http.server 8765
```

## 二、自动化任务（Cron 推送 QQ）

| 时间 | 内容 | 触发 | 静默？ |
|------|------|------|--------|
| 工作日 9:00 | 早盘推荐 4 只 | `morning_picker.py` | 否（必推） |
| 工作日 9:00-15:00 每 30 分钟 | 风控监控 | `risk_snapshot.py` | 是（仅异常时推） |
| 工作日 15:35 | 每日日报 | `daily_runner.py` | 否（必推） |

所有推送都到你 QQ。

## 三、核心数据

**SQLite 数据库** `quant_trader_local.db`：
- `sim_accounts` - 模拟账户（1 个 demo）
- `sim_positions` - 当前持仓（5 只 demo 票）
- `trade_logs` - 交易历史
- `stock_daily` / `stock_info` - 行情数据（待填充）
- 其他表：daily_reports, market_sentiment, sim_positions, stock_selections, strategies, users

**重新初始化 demo 数据**：
```bash
python3 seed_sim.py --reset && python3 seed_sim.py
```

## 四、关键发现（决策依据）

1. **RSI 策略最优** — 1.5 年回测均收益 +7.56%，3/4 时间窗正收益
2. **MACD 完全失效** — 4/4 窗口全负，建议排除
3. **BOLL 最稳** — 标准差 5.54，适合做对冲
4. **推荐组合**：RSI 主策略 + BOLL 对冲
5. **风控硬规则**：单票 20% / 个股 -8% / 回撤 -15% / 信号风暴自动熔断

## 五、用户操作流程

### 场景 1：每天看早盘
1. 9:00 收到 QQ 推送（4 只推荐）
2. 点开链接看 HTML 详情（信号 + 推荐分 + 理由）
3. **人工二次确认**（看新闻、情绪、板块）后考虑买入

### 场景 2：每天看日报
1. 15:35 收到 QQ 推送
2. 看今日 5 只 demo 票的行情
3. 看 9 条策略信号
4. 看 dashboard 看累计盈亏

### 场景 3：风控告警
1. 9:00-15:00 之间，如果持仓触发止损/回撤接近上限
2. 30 分钟内收到告警推送
3. 立刻点开风控驾驶舱
4. 考虑手动卖出/加仓

### 场景 4：回测新策略
1. 写一个新的 strategy 类（继承 StrategyBase）
2. 写一个 `run_xxx.py` 脚本：拉数据 → 跑策略 → 输出结果
3. 看 HTML 报告

## 六、配置位置

- `config/settings.yaml` - 全局配置（数据库/路径）
- `config/strategies.yaml` - 策略参数
- `risk/manager.py` - 风控规则（硬编码默认值，可热加载）
- `web/index.html` - 主页导航卡片

## 七、文件结构

```
quant_trader/
├── backtest/         # 回测引擎（已修 bug）
├── config/           # 配置
├── core/             # SQLAlchemy 模型 + 数据库连接
├── data/             # 数据获取
├── docs/             # 文档
│   ├── CHECKLIST.md  # 实施路线图（3 阶段）
│   └── USER_GUIDE.md # 本文档
├── risk/             # 风控 v2.0（12 条规则）
├── strategy/         # 5 个内置策略
├── web/              # 9 个 HTML 页面
│   ├── daily/        # 每日日报
│   └── morning/      # 早盘推荐
├── daily_runner.py   # 日报脚本
├── morning_picker.py # 早盘选股
├── risk_snapshot.py  # 风控状态
├── seed_sim.py       # 初始化 demo 账户
├── tests/            # 单元测试
├── quant_trader_local.db  # SQLite
└── requirements.txt
```

## 八、依赖

```bash
pip install -r requirements.txt
```

核心：pandas, numpy, pyyaml, requests, sqlalchemy, apscheduler, easytrader

## 九、当前限制 / 未来要做的

- ⏳ easytrader 实盘对接（需大爷本机券商客户端）
- ⏳ 选股/研判真实数据接入（宏观/政策/舆情/资金）
- ⏳ 全 A 股行情数据落地到 stock_daily 表
- ⏳ 主策略参数调优（RSI period 7/14/21, 阈值 25/30/35）
- ⏳ 多账户管理（目前只有 1 个 demo）
- ⏳ 周末复盘报告（每周六跑推荐胜率）

## 十、故障排查

**Q: 页面打不开 / 502**
A: `python3 -m http.server 8765` 是否在跑？检查端口

**Q: 数据没更新**
A: 手动跑 `python3 risk_snapshot.py` 或 `python3 daily_runner.py`

**Q: 收不到 QQ 推送**
A: 检查 cron job 状态：`/cron list`；手动 trigger：`/cron run <job_id>`

**Q: 模拟盘想改持仓**
A: 直接改 SQLite（不推荐），或写一个 buy/sell 工具

---

_更新于 2026-06-02 · 自动生成的 9 个页面 + 3 个 cron job + 12 条风控规则_
