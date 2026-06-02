"""
市场情绪分析模块
NLP情感分析 + 多维评分卡
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta


class SentimentAnalyzer:
    """市场情绪分析器"""
    
    def __init__(self):
        self.positive_words = ['上涨', '利好', '突破', '增长', '盈利', '新高', '强势', '看好', '买入', '推荐']
        self.negative_words = ['下跌', '利空', '跌破', '亏损', '新低', '弱势', '看空', '卖出', '减持', '风险']
    
    def analyze_sentiment(self, text: str) -> float:
        """
        分析文本情感得分 (-1 ~ 1)
        :param text: 待分析的文本
        :return: 情感得分
        """
        if not text:
            return 0.0
        
        score = 0.0
        total_words = len([c for c in text if c.isalnum()])
        
        if total_words == 0:
            return 0.0
        
        positive_count = sum(1 for word in self.positive_words if word in text)
        negative_count = sum(1 for word in self.negative_words if word in text)
        
        score = (positive_count - negative_count) / total_words * 10
        
        # 限制在 -1 ~ 1 之间
        return max(-1.0, min(1.0, score))
    
    def analyze_news_batch(self, news_list: list) -> dict:
        """
        批量分析新闻情感
        :param news_list: 新闻列表 [{title: str, date: str}, ...]
        :return: 分析结果
        """
        sentiments = []
        for news in news_list:
            sentiment = self.analyze_sentiment(news.get('title', ''))
            sentiments.append({
                'title': news.get('title', ''),
                'date': news.get('date', ''),
                'sentiment': sentiment
            })
        
        # 计算平均情感得分
        if sentiments:
            avg_sentiment = sum(s['sentiment'] for s in sentiments) / len(sentiments)
        else:
            avg_sentiment = 0.0
        
        return {
            'sentiments': sentiments,
            'average_sentiment': avg_sentiment,
            'positive_count': sum(1 for s in sentiments if s['sentiment'] > 0),
            'negative_count': sum(1 for s in sentiments if s['sentiment'] < 0),
            'neutral_count': sum(1 for s in sentiments if s['sentiment'] == 0)
        }
    
    def calculate_composite_score(self, macro_score: float = 0.0, 
                                  policy_score: float = 0.0, 
                                  sentiment_score: float = 0.0, 
                                  capital_score: float = 0.0) -> dict:
        """
        计算综合评分
        :param macro_score: 宏观景气度评分 (-1 ~ 1)
        :param policy_score: 政策热度评分 (-1 ~ 1)
        :param sentiment_score: 舆情情绪评分 (-1 ~ 1)
        :param capital_score: 资金博弈评分 (-1 ~ 1)
        :return: 综合评分结果
        """
        # 权重分配
        weights = {
            'macro': 0.25,
            'policy': 0.25,
            'sentiment': 0.25,
            'capital': 0.25
        }
        
        # 计算加权综合评分
        composite_score = (
            macro_score * weights['macro'] +
            policy_score * weights['policy'] +
            sentiment_score * weights['sentiment'] +
            capital_score * weights['capital']
        )
        
        # 评分等级
        if composite_score >= 0.7:
            level = '强势'
        elif composite_score >= 0.3:
            level = '偏强'
        elif composite_score >= -0.3:
            level = '中性'
        elif composite_score >= -0.7:
            level = '偏弱'
        else:
            level = '弱势'
        
        return {
            'macro_score': macro_score,
            'policy_score': policy_score,
            'sentiment_score': sentiment_score,
            'capital_score': capital_score,
            'composite_score': composite_score,
            'level': level,
            'timestamp': datetime.now()
        }
