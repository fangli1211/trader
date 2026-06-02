"""
用户认证API
注册、登录、用户信息管理
"""
import os
import sys
import bcrypt
from datetime import datetime
from flask import Blueprint, request, jsonify, session
from core.database import get_db_session
from core.models import User

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')


def hash_password(password):
    """密码加密"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def check_password(password, password_hash):
    """验证密码"""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    email = data.get('email', '').strip()
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'})
    
    if len(password) < 6:
        return jsonify({'success': False, 'message': '密码至少6位'})
    
    session = get_db_session()
    try:
        existing = session.query(User).filter_by(username=username).first()
        if existing:
            return jsonify({'success': False, 'message': '用户名已存在'})
        
        user = User(
            username=username,
            password_hash=hash_password(password),
            email=email,
            role='user',
            is_active=True
        )
        session.add(user)
        session.commit()
        
        return jsonify({
            'success': True,
            'message': '注册成功',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role
            }
        })
    except Exception as e:
        session.rollback()
        return jsonify({'success': False, 'message': f'注册失败: {str(e)}'})
    finally:
        session.close()


@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    session = get_db_session()
    try:
        user = session.query(User).filter_by(username=username).first()
        
        if not user or not check_password(password, user.password_hash):
            return jsonify({'success': False, 'message': '用户名或密码错误'})
        
        if not user.is_active:
            return jsonify({'success': False, 'message': '用户已禁用'})
        
        user.last_login = datetime.now()
        session.commit()
        
        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role
            }
        })
    except Exception as e:
        session.rollback()
        return jsonify({'success': False, 'message': f'登录失败: {str(e)}'})
    finally:
        session.close()


@auth_bp.route('/user/info', methods=['GET'])
def get_user_info():
    """获取当前用户信息"""
    user_id = request.args.get('user_id', 0, type=int)
    
    if not user_id:
        return jsonify({'success': False, 'message': '未登录'})
    
    session_db = get_db_session()
    try:
        user = session_db.query(User).filter_by(id=user_id).first()
        
        if not user:
            return jsonify({'success': False, 'message': '用户不存在'})
        
        return jsonify({
            'success': True,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'created_at': user.created_at.strftime('%Y-%m-%d %H:%M:%S') if user.created_at else None,
                'last_login': user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else None
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'获取用户信息失败: {str(e)}'})
    finally:
        session_db.close()


@auth_bp.route('/user/password', methods=['PUT'])
def change_password():
    """修改密码"""
    data = request.get_json()
    user_id = data.get('user_id', 0)
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    
    if not user_id or not old_password or not new_password:
        return jsonify({'success': False, 'message': '参数不完整'})
    
    if len(new_password) < 6:
        return jsonify({'success': False, 'message': '新密码至少6位'})
    
    session_db = get_db_session()
    try:
        user = session_db.query(User).filter_by(id=user_id).first()
        
        if not user:
            return jsonify({'success': False, 'message': '用户不存在'})
        
        if not check_password(old_password, user.password_hash):
            return jsonify({'success': False, 'message': '原密码错误'})
        
        user.password_hash = hash_password(new_password)
        session_db.commit()
        
        return jsonify({'success': True, 'message': '密码修改成功'})
    except Exception as e:
        session_db.rollback()
        return jsonify({'success': False, 'message': f'修改密码失败: {str(e)}'})
    finally:
        session_db.close()
