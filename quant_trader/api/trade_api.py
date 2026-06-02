"""
模拟交易API
账户管理、持仓查询、买卖交易
"""
from datetime import datetime, date
from flask import Blueprint, request, jsonify
from core.database import get_db_session
from core.models import SimAccount, SimPosition, TradeLog, StockDaily

trade_bp = Blueprint('trade', __name__, url_prefix='/api/trade')


def get_market_price(session_db, stock_code):
    """获取股票最新收盘价"""
    latest = session_db.query(StockDaily).filter(
        StockDaily.stock_code == stock_code
    ).order_by(StockDaily.trade_date.desc()).first()
    return latest.close if latest else None


def calc_commission(amount):
    """计算佣金（万三，最低5元）"""
    commission = max(amount * 0.0003, 5)
    return round(commission, 2)


def calc_stamp_tax(amount):
    """计算印花税（千一）"""
    return round(amount * 0.001, 2)


# ==================== 账户管理 ====================

@trade_bp.route('/accounts', methods=['GET'])
def get_accounts():
    """获取用户的所有模拟账户"""
    user_id = request.args.get('user_id', 0, type=int)
    
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'})
    
    session_db = get_db_session()
    try:
        accounts = session_db.query(SimAccount).filter_by(user_id=user_id, status=1).all()
        
        result = []
        for acc in accounts:
            # 获取持仓信息
            positions = session_db.query(SimPosition).filter_by(account_id=acc.id).all()
            total_market_value = sum(p.market_value or 0 for p in positions)
            total_assets = acc.current_cash + total_market_value
            
            # 计算总资产变化
            pnl = total_assets - acc.initial_cash
            pnl_ratio = (pnl / acc.initial_cash * 100) if acc.initial_cash > 0 else 0
            
            result.append({
                'id': acc.id,
                'account_name': acc.account_name,
                'initial_cash': acc.initial_cash,
                'current_cash': acc.current_cash,
                'market_value': total_market_value,
                'total_assets': total_assets,
                'pnl': pnl,
                'pnl_ratio': round(pnl_ratio, 2),
                'positions_count': len(positions),
                'created_at': acc.created_at.strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return jsonify({'success': True, 'accounts': result})
    except Exception as e:
        return jsonify({'success': False, 'message': f'获取账户失败: {str(e)}'})
    finally:
        session_db.close()


@trade_bp.route('/accounts/create', methods=['POST'])
def create_account():
    """创建新的模拟账户"""
    data = request.get_json()
    user_id = data.get('user_id', 0)
    account_name = data.get('account_name', '').strip()
    initial_cash = data.get('initial_cash', 100000)
    
    if not user_id or not account_name:
        return jsonify({'success': False, 'message': '参数不完整'})
    
    if initial_cash < 10000:
        return jsonify({'success': False, 'message': '初始资金至少1万元'})
    
    session_db = get_db_session()
    try:
        account = SimAccount(
            user_id=user_id,
            account_name=account_name,
            initial_cash=initial_cash,
            current_cash=initial_cash,
            status=1
        )
        session_db.add(account)
        session_db.commit()
        
        return jsonify({
            'success': True,
            'message': '账户创建成功',
            'account': {
                'id': account.id,
                'account_name': account.account_name,
                'initial_cash': account.initial_cash,
                'current_cash': account.current_cash
            }
        })
    except Exception as e:
        session_db.rollback()
        return jsonify({'success': False, 'message': f'创建账户失败: {str(e)}'})
    finally:
        session_db.close()


# ==================== 持仓管理 ====================

@trade_bp.route('/positions', methods=['GET'])
def get_positions():
    """获取账户持仓"""
    account_id = request.args.get('account_id', 0, type=int)
    
    if not account_id:
        return jsonify({'success': False, 'message': '参数不完整'})
    
    session_db = get_db_session()
    try:
        positions = session_db.query(SimPosition).filter_by(account_id=account_id).all()
        
        result = []
        for pos in positions:
            result.append({
                'id': pos.id,
                'stock_code': pos.stock_code,
                'stock_name': pos.stock_name,
                'shares': pos.shares,
                'cost_price': pos.cost_price,
                'current_price': pos.current_price,
                'market_value': pos.market_value,
                'pnl': pos.pnl,
                'pnl_ratio': pos.pnl_ratio
            })
        
        return jsonify({'success': True, 'positions': result})
    except Exception as e:
        return jsonify({'success': False, 'message': f'获取持仓失败: {str(e)}'})
    finally:
        session_db.close()


# ==================== 交易操作 ====================

@trade_bp.route('/buy', methods=['POST'])
def buy_stock():
    """买入股票"""
    data = request.get_json()
    account_id = data.get('account_id', 0)
    stock_code = data.get('stock_code', '').strip()
    price = data.get('price', 0)
    shares = data.get('shares', 0)
    note = data.get('note', '')
    
    if not account_id or not stock_code or not price or not shares:
        return jsonify({'success': False, 'message': '参数不完整'})
    
    if shares <= 0 or price <= 0:
        return jsonify({'success': False, 'message': '价格和数量必须大于0'})
    
    # A股最小下单100股，且为100的整数倍
    if shares < 100 or shares % 100 != 0:
        return jsonify({'success': False, 'message': '买入数量必须为100的整数倍'})
    
    session_db = get_db_session()
    try:
        # 获取账户
        account = session_db.query(SimAccount).filter_by(id=account_id, status=1).first()
        if not account:
            return jsonify({'success': False, 'message': '账户不存在或已关闭'})
        
        # 获取股票最新价格验证
        latest_price = get_market_price(session_db, stock_code)
        if not latest_price:
            return jsonify({'success': False, 'message': f'无法获取{stock_code}的价格数据'})
        
        if abs(price - latest_price) / latest_price > 0.1:  # 价格偏离超过10%
            return jsonify({'success': False, 'message': f'价格偏离过大，最新价{latest_price:.2f}'})
        
        amount = price * shares
        commission = calc_commission(amount)
        total_cost = amount + commission
        
        # 检查资金是否充足
        if account.current_cash < total_cost:
            return jsonify({'success': False, 'message': f'资金不足，需要{total_cost:.2f}，可用{account.current_cash:.2f}'})
        
        # 扣款
        account.current_cash -= total_cost
        
        # 更新或创建持仓
        position = session_db.query(SimPosition).filter_by(
            account_id=account_id, stock_code=stock_code
        ).first()
        
        if position:
            # 加仓，计算均价
            total_shares = position.shares + shares
            avg_cost = (position.cost_price * position.shares + price * shares) / total_shares
            position.shares = total_shares
            position.cost_price = round(avg_cost, 2)
        else:
            # 新建持仓
            position = SimPosition(
                account_id=account_id,
                stock_code=stock_code,
                shares=shares,
                cost_price=price
            )
            session_db.add(position)
        
        # 记录交易
        trade_log = TradeLog(
            account_id=account_id,
            stock_code=stock_code,
            trade_type='BUY',
            price=price,
            shares=shares,
            amount=amount,
            commission=commission,
            trade_date=datetime.now(),
            note=note
        )
        session_db.add(trade_log)
        
        session_db.commit()
        
        return jsonify({
            'success': True,
            'message': f'买入成功 {stock_code} {shares}股',
            'trade': {
                'stock_code': stock_code,
                'shares': shares,
                'price': price,
                'amount': amount,
                'commission': commission,
                'remaining_cash': account.current_cash
            }
        })
    except Exception as e:
        session_db.rollback()
        return jsonify({'success': False, 'message': f'买入失败: {str(e)}'})
    finally:
        session_db.close()


@trade_bp.route('/sell', methods=['POST'])
def sell_stock():
    """卖出股票"""
    data = request.get_json()
    account_id = data.get('account_id', 0)
    stock_code = data.get('stock_code', '').strip()
    price = data.get('price', 0)
    shares = data.get('shares', 0)
    note = data.get('note', '')
    
    if not account_id or not stock_code or not price or not shares:
        return jsonify({'success': False, 'message': '参数不完整'})
    
    if shares <= 0 or price <= 0:
        return jsonify({'success': False, 'message': '价格和数量必须大于0'})
    
    if shares % 100 != 0:
        return jsonify({'success': False, 'message': '卖出数量必须为100的整数倍'})
    
    session_db = get_db_session()
    try:
        # 获取持仓
        position = session_db.query(SimPosition).filter_by(
            account_id=account_id, stock_code=stock_code
        ).first()
        
        if not position or position.shares < shares:
            return jsonify({'success': False, 'message': f'持仓不足，当前持有{position.shares if position else 0}股'})
        
        # 获取股票最新价格验证
        latest_price = get_market_price(session_db, stock_code)
        if not latest_price:
            return jsonify({'success': False, 'message': f'无法获取{stock_code}的价格数据'})
        
        if abs(price - latest_price) / latest_price > 0.1:
            return jsonify({'success': False, 'message': f'价格偏离过大，最新价{latest_price:.2f}'})
        
        amount = price * shares
        commission = calc_commission(amount)
        stamp_tax = calc_stamp_tax(amount)
        net_amount = amount - commission - stamp_tax
        
        # 更新现金
        account = session_db.query(SimAccount).filter_by(id=account_id).first()
        account.current_cash += net_amount
        
        # 更新持仓
        position.shares -= shares
        if position.shares == 0:
            session_db.delete(position)
        
        # 记录交易
        trade_log = TradeLog(
            account_id=account_id,
            stock_code=stock_code,
            trade_type='SELL',
            price=price,
            shares=shares,
            amount=amount,
            commission=commission,
            stamp_tax=stamp_tax,
            trade_date=datetime.now(),
            note=note
        )
        session_db.add(trade_log)
        
        session_db.commit()
        
        return jsonify({
            'success': True,
            'message': f'卖出成功 {stock_code} {shares}股',
            'trade': {
                'stock_code': stock_code,
                'shares': shares,
                'price': price,
                'amount': amount,
                'commission': commission,
                'stamp_tax': stamp_tax,
                'net_amount': net_amount
            }
        })
    except Exception as e:
        session_db.rollback()
        return jsonify({'success': False, 'message': f'卖出失败: {str(e)}'})
    finally:
        session_db.close()
