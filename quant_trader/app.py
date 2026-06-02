"""
Quant Trader Web 应用
整合所有API和前端页面
"""
import os
import sys
from flask import Flask, send_from_directory, jsonify

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api.auth import auth_bp
from api.trade_api import trade_bp
from api.selection_api import selection_bp

app = Flask(__name__, static_folder='web', static_url_path='')
app.secret_key = 'quant_trader_secret_key_2024'

# 注册蓝图
app.register_blueprint(auth_bp)
app.register_blueprint(trade_bp)
app.register_blueprint(selection_bp)

# 静态文件服务
@app.route('/')
def index():
    return send_from_directory('web', 'index.html')

# 报告文件服务
REPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

@app.route('/data/<path:filename>')
def serve_report(filename):
    return send_from_directory(REPORT_DIR, filename)

# 健康检查
@app.route('/api/health')
def health():
    return jsonify({'status': 'ok', 'version': '2.0'})

if __name__ == '__main__':
    print("🚀 Quant Trader Web 服务启动中...")
    print("📊 访问地址: http://localhost:8080")
    app.run(host='0.0.0.0', port=9080, debug=True)
