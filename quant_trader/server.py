"""
Quant Trader - 本地 Web 服务
启动后访问 http://localhost:8080 查看报告
"""
import http.server
import socketserver
import os
import json
import sys
from datetime import datetime

PORT = 8080
REPORT_DIR = './data'

# 创建报告目录
os.makedirs(REPORT_DIR, exist_ok=True)


class ReportHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(self.get_index_html().encode('utf-8'))
        elif self.path.startswith('/api/'):
            self.handle_api()
        else:
            super().do_GET()

    def get_index_html(self):
        return f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Quant Trader 控制面板</title>
    <style>
        body {{
            background: #0a0e17;
            color: #c0c8d8;
            font-family: -apple-system, sans-serif;
            margin: 0;
            padding: 20px;
        }}
        h1 {{
            color: #4fc3f7;
            border-bottom: 2px solid #4fc3f7;
            padding-bottom: 10px;
        }}
        .report-list {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}
        .report-card {{
            background: #1a1e2e;
            border-radius: 8px;
            padding: 20px;
            border: 1px solid #2a2e3e;
        }}
        .report-card h3 {{
            margin-top: 0;
            color: #4fc3f7;
        }}
        .report-card a {{
            display: inline-block;
            background: #1976d2;
            color: white;
            padding: 10px 20px;
            text-decoration: none;
            border-radius: 4px;
            margin-top: 10px;
        }}
        .report-card a:hover {{
            background: #1565c0;
        }}
        .status {{
            color: #66bb6a;
            font-size: 14px;
        }}
        .status.error {{
            color: #ef5350;
        }}
    </style>
</head>
<body>
    <h1>📊 Quant Trader 控制面板</h1>
    <p class="status">服务器时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    
    <h2>回测报告</h2>
    <div class="report-list">
        <div class="report-card">
            <h3>📈 回测报告</h3>
            <p>回测结果可视化报告</p>
            <a href="/data/test_report.html" target="_blank">打开报告</a>
        </div>
        <div class="report-card">
            <h3>📋 每日报告</h3>
            <p>每日持仓和盈亏报告</p>
            <a href="/data/test_daily.html" target="_blank">打开报告</a>
        </div>
        <div class="report-card">
            <h3>💼 持仓报告</h3>
            <p>当前持仓明细和盈亏</p>
            <a href="/data/test_position.html" target="_blank">打开报告</a>
        </div>
    </div>
    
    <h2>运行回测</h2>
    <div class="report-card">
        <h3>🚀 启动回测</h3>
        <p>运行回测生成新报告</p>
        <code style="background:#1a1e2e;padding:10px;display:block;border-radius:4px;">
            python main_backtest.py --strategy ma_cross --days 365
        </code>
    </div>
    
    <h2>API 接口</h2>
    <div class="report-list">
        <div class="report-card">
            <h3>📡 系统状态</h3>
            <p>获取系统运行状态</p>
            <a href="/api/status">/api/status</a>
        </div>
        <div class="report-card">
            <h3>📁 文件列表</h3>
            <p>查看可用报告文件</p>
            <a href="/api/files">/api/files</a>
        </div>
    </div>
</body>
</html>'''

    def handle_api(self):
        if self.path == '/api/status':
            self.send_json({
                'status': 'running',
                'port': PORT,
                'time': datetime.now().isoformat(),
                'reports_dir': REPORT_DIR
            })
        elif self.path == '/api/files':
            files = []
            if os.path.exists(REPORT_DIR):
                for f in os.listdir(REPORT_DIR):
                    if f.endswith('.html'):
                        size = os.path.getsize(os.path.join(REPORT_DIR, f))
                        files.append({
                            'name': f,
                            'size': size,
                            'url': f'/data/{f}'
                        })
            self.send_json({'files': files})
        else:
            self.send_error(404)

    def send_json(self, data):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))


if __name__ == '__main__':
    with socketserver.TCPServer(("", PORT), ReportHandler) as httpd:
        print(f"🚀 Quant Trader 服务已启动")
        print(f"📊 访问地址: http://localhost:{PORT}")
        print(f"📁 报告目录: {REPORT_DIR}")
        print(f"🔒 按 Ctrl+C 停止服务")
        httpd.serve_forever()
