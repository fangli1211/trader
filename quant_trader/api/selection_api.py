"""
智能选股API
多因子选股、策略推荐、选股历史
"""
import pandas as pd
import numpy as np
from datetime import datetime, date
from flask import Blueprint, request, jsonify
from core.database import get_db_session
from core.models import StockDaily, StockInfo, StockSelection, SimAccount, SimPosition
import json

selection_bp = Blueprint('selection', __name__, url_prefix='/api/selection')


def calc_indicators(df):
    """计算技术指标"""
    if len(df) < 60:
        return None
    
    df = df.copy()
    df['ma5'] = df['close'].rolling(5).mean()
    df['ma10'] = df['close'].rolling(10).mean()
    df['ma20'] = df['close'].rolling(20).mean()
    df['ma60'] = df['close'].rolling(60).mean()
    
    # MACD
    ema12 = df['close'].ewm(span=12).mean()
    ema26 = df['close'].ewm(span=26).mean()
    df['macd_dif'] = ema12 - ema26
    df['macd_dea'] = df['macd_dif'].ewm(span=9).mean()
    df['macd_hist'] = 2 * (df['macd_dif'] - df['macd_dea'])
    
    # RSI
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # 布林带
    df['bb_mid'] = df['close'].rolling(20).mean()
    df['bb_upper'] = df['bb_mid'] + 2 * df['close'].rolling(20).std()
    df['bb_lower'] = df['bb_mid'] - 2 * df['close'].rolling(20).std()
    
    # 成交量均线
    df['vol_ma5'] = df['volume'].rolling(5).mean()
    df['vol_ma20'] = df['volume'].rolling(20).mean()
    
    # 涨跌幅
    df['pct_change'] = df['close'].pct_change() * 100
    
    return df


def score_stock(df, stock_info=None):
    """多因子打分"""
    if len(df) < 60 or not stock_info:
        return 0, {}
    
    scores = {}
    df = calc_indicators(df)
    if df is None:
        return 0, {}
    
    latest = df.iloc[-1]
    prev = df.iloc[-2]
    
    # 1. 趋势因子 (0-25分)
    trend_score = 0
    if latest['ma5'] > latest['ma10'] > latest['ma20']:
        trend_score += 15  # 多头排列
    elif latest['ma5'] > latest['ma20']:
        trend_score += 8
    
    if latest['close'] > latest['ma20']:
        trend_score += 10  # 价格在20日均线上方
    
    scores['trend'] = trend_score
    
    # 2. MACD因子 (0-20分)
    macd_score = 0
    if latest['macd_dif'] > latest['macd_dea'] and prev['macd_dif'] <= prev['macd_dea']:
        macd_score += 15  # MACD金叉
    elif latest['macd_dif'] > latest['macd_dea']:
        macd_score += 8
    if latest['macd_hist'] > 0:
        macd_score += 5
    scores['macd'] = macd_score
    
    # 3. RSI因子 (0-15分)
    rsi_score = 0
    if 30 < latest['rsi'] < 70:
        rsi_score = 10  # 正常区间
    if latest['rsi'] < 40:
        rsi_score += 5  # 偏超卖，可能有反弹机会
    elif latest['rsi'] > 60:
        rsi_score += 3
    scores['rsi'] = rsi_score
    
    # 4. 量价因子 (0-20分)
    vol_score = 0
    if latest['volume'] > latest['vol_ma5'] * 1.2:
        vol_score += 10  # 放量
    if latest['pct_change'] > 0 and latest['volume'] > latest['vol_ma5']:
        vol_score += 10  # 放量上涨
    elif latest['pct_change'] < 0 and latest['volume'] < latest['vol_ma20']:
        vol_score += 5  # 缩量下跌
    scores['volume'] = vol_score
    
    # 5. 基本面因子 (0-20分)
    base_score = 0
    if stock_info:
        if stock_info.market_cap and stock_info.market_cap > 10e9:
            base_score += 10  # 大盘股
        if stock_info.industry:
            base_score += 10  # 有行业信息
    scores['fundamental'] = base_score
    
    total_score = sum(scores.values())
    return total_score, scores


@selection_bp.route('/scan', methods=['POST'])
def scan_stocks():
    """智能选股扫描"""
    data = request.get_json()
    user_id = data.get('user_id', 0)
    strategies = data.get('strategies', [])  # 选股策略列表
    min_score = data.get('min_score', 60)
    
    if not user_id:
        return jsonify({'success': False, 'message': '请先登录'})
    
    session_db = get_db_session()
    try:
        # 获取所有活跃股票
        stocks = session_db.query(StockInfo).filter_by(status=1).all()
        
        results = []
        for stock in stocks:
            # 获取日线数据
            daily_data = session_db.query(StockDaily).filter(
                StockDaily.stock_code == stock.stock_code
            ).order_by(StockDaily.trade_date.desc()).limit(120).all()
            
            if len(daily_data) < 60:
                continue
            
            # 构建DataFrame
            df_data = [{
                'trade_date': d.trade_date,
                'open': d.open,
                'high': d.high,
                'low': d.low,
                'close': d.close,
                'volume': d.volume,
                'amount': d.amount,
                'pct_change': d.pct_change
            } for d in daily_data]
            df_data.reverse()
            df = pd.DataFrame(df_data)
            
            # 打分
            total_score, score_details = score_stock(df, stock)
            
            # 策略匹配
            matched_strategies = []
            latest = df.iloc[-1]
            
            # 均线策略
            if 'ma' in strategies:
                if latest['ma5'] > latest['ma10'] > latest['ma20']:
                    matched_strategies.append('均线多头排列')
            
            # MACD策略
            if 'macd' in strategies:
                prev = df.iloc[-2]
                if latest['macd_dif'] > latest['macd_dea'] and prev['macd_dif'] <= prev['macd_dea']:
                    matched_strategies.append('MACD金叉')
                elif latest['macd_dif'] > latest['macd_dea']:
                    matched_strategies.append('MACD多头')
            
            # RSI策略
            if 'rsi' in strategies:
                if latest['rsi'] < 30:
                    matched_strategies.append('RSI超卖')
                elif 40 < latest['rsi'] < 60:
                    matched_strategies.append('RSI中性')
            
            # 放量策略
            if 'volume' in strategies:
                if latest['volume'] > latest['vol_ma5'] * 1.5:
                    matched_strategies.append('放量突破')
            
            # 布林带策略
            if 'boll' in strategies:
                if latest['close'] < latest['bb_lower']:
                    matched_strategies.append('触及布林下轨')
                elif latest['close'] > latest['bb_upper']:
                    matched_strategies.append('触及布林上轨')
            
            if total_score >= min_score and len(matched_strategies) > 0:
                # 保存选股结果
                selection = StockSelection(
                    user_id=user_id,
                    stock_code=stock.stock_code,
                    stock_name=stock.stock_name,
                    strategy=', '.join(matched_strategies),
                    score=total_score,
                    reason=', '.join(matched_strategies[:3]),
                    trade_date=date.today()
                )
                session_db.add(selection)
                
                results.append({
                    'stock_code': stock.stock_code,
                    'stock_name': stock.stock_name,
                    'score': round(total_score, 1),
                    'strategies': matched_strategies,
                    'reason': ', '.join(matched_strategies[:3]),
                    'price': latest['close'],
                    'pct_change': round(latest['pct_change'], 2),
                    'score_details': score_details
                })
        
        session_db.commit()
        
        # 按分数排序
        results.sort(key=lambda x: x['score'], reverse=True)
        
        return jsonify({
            'success': True,
            'message': f'扫描完成，找到{len(results)}只符合条件的股票',
            'count': len(results),
            'stocks': results
        })
    except Exception as e:
        session_db.rollback()
        return jsonify({'success': False, 'message': f'选股失败: {str(e)}'})
    finally:
        session_db.close()


@selection_bp.route('/history', methods=['GET'])
def get_selection_history():
    """获取选股历史"""
    user_id = request.args.get('user_id', 0, type=int)
    
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'})
    
    session_db = get_db_session()
    try:
        selections = session_db.query(StockSelection).filter_by(user_id=user_id).order_by(
            StockSelection.created_at.desc()
        ).limit(100).all()
        
        result = []
        for s in selections:
            result.append({
                'id': s.id,
                'stock_code': s.stock_code,
                'stock_name': s.stock_name,
                'strategy': s.strategy,
                'score': s.score,
                'reason': s.reason,
                'trade_date': s.trade_date.strftime('%Y-%m-%d') if s.trade_date else None,
                'status': s.status,
                'created_at': s.created_at.strftime('%Y-%m-%d %H:%M:%S') if s.created_at else None
            })
        
        return jsonify({'success': True, 'history': result})
    except Exception as e:
        return jsonify({'success': False, 'message': f'获取历史失败: {str(e)}'})
    finally:
        session_db.close()


@selection_bp.route('/strategies', methods=['GET'])
def get_available_strategies():
    """获取可用策略列表"""
    strategies = [
        {'id': 'ma', 'name': '均线策略', 'desc': '均线多头/空头排列'},
        {'id': 'macd', 'name': 'MACD策略', 'desc': 'MACD金叉/死叉'},
        {'id': 'rsi', 'name': 'RSI策略', 'desc': '超买/超卖判断'},
        {'id': 'volume', 'name': '量能策略', 'desc': '放量/缩量分析'},
        {'id': 'boll', 'name': '布林带策略', 'desc': '布林带突破/触及'},
        {'id': 'momentum', 'name': '动量策略', 'desc': '趋势动量分析'},
    ]
    return jsonify({'success': True, 'strategies': strategies})
