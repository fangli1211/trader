"""
配置加载模块
从YAML配置文件加载配置
"""
import yaml
import os


class Config:
    """全局配置类"""
    
    _instance = None
    _config = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._config is None:
            self._load_config()
    
    def _load_config(self):
        """加载配置文件"""
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'config', 'settings.yaml'
        )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self._config = yaml.safe_load(f)
    
    @property
    def database(self):
        """数据库配置"""
        return self._config.get('database', {})
    
    @property
    def backtest(self):
        """回测配置"""
        return self._config.get('backtest', {})
    
    @property
    def trading(self):
        """交易配置"""
        return self._config.get('trading', {})
    
    @property
    def strategy(self):
        """策略配置"""
        return self._config.get('strategy', {})
    
    @property
    def macd(self):
        """MACD策略参数"""
        return self._config.get('macd', {})
    
    @property
    def boll(self):
        """布林带策略参数"""
        return self._config.get('boll', {})
    
    @property
    def rsi(self):
        """RSI策略参数"""
        return self._config.get('rsi', {})
    
    @property
    def momentum(self):
        """动量选股参数"""
        return self._config.get('momentum', {})
    
    @property
    def selection(self):
        """选股条件"""
        return self._config.get('selection', {})
    
    @property
    def sentiment(self):
        """市场情绪因子权重"""
        return self._config.get('sentiment', {})
    
    @property
    def data_cfg(self):
        """数据配置"""
        return self._config.get('data', {})
    
    @property
    def live(self):
        """实盘交易配置"""
        return self._config.get('live', {})
    
    @property
    def notify(self):
        """通知配置"""
        return self._config.get('notify', {})
    
    @property
    def logging_cfg(self):
        """日志配置"""
        return self._config.get('logging', {})
    
    @property
    def system(self):
        """系统配置"""
        return self._config.get('system', {})
    
    @property
    def risk(self):
        """风控配置（兼容旧代码）"""
        return self._config.get('trading', {})
    
    @property
    def risk_cfg(self):
        """风控配置（新代码用）"""
        return self._config.get('trading', {})
    
    def get_strategy_params(self, strategy_name):
        """获取指定策略的参数"""
        strategy_names = {
            'ma_cross': 'strategy',
            'macd': 'macd',
            'boll': 'boll',
            'rsi': 'rsi',
            'momentum': 'momentum',
        }
        if strategy_name in strategy_names:
            config_key = strategy_names[strategy_name]
            if config_key == 'strategy':
                return self._config.get(config_key, {}).get('params', {})
            return self._config.get(config_key, {})
        return {}
    
    def get(self, key, default=None):
        """获取配置项"""
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default
        return value
