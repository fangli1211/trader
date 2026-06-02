"""
通知模块
告警推送（QQ、邮件等）
"""
import json
import os
from datetime import datetime
from config.config import Config


class Notifier:
    """通知器"""
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.qqbot = self.config.get('qqbot', {})
        self.email = self.config.get('email', {})
        self.alert_log_file = self.config.get('alert_log_file', 'data/alerts.json')
    
    def send_qq_message(self, message: str) -> bool:
        """发送QQ消息（通过QQBot API）"""
        try:
            # QQBot API 配置
            app_id = self.qqbot.get('appid')
            secret = self.qqbot.get('secret')
            user_id = self.qqbot.get('user_id')
            
            if not app_id or not secret or not user_id:
                print(f"[通知] QQBot配置不全，记录到日志")
                self._save_alert_log({'type': 'qq_message', 'message': message, 'status': 'logged'})
                return False
            
            # 调用QQBot API发送私聊消息
            import requests
            token_url = "https://api.sgroup.qq.com/openapi/oauth2/token"
            token_resp = requests.post(token_url, json={
                'appid': app_id,
                'secret': secret,
                'grant_type': 'client_credentials'
            })
            token_resp.raise_for_status()
            token = token_resp.json().get('access_token', '')
            
            # 获取openid
            openid_url = f"https://api.sgroup.qq.com/user/{user_id}"
            openid_resp = requests.get(openid_url, headers={'Authorization': f'QQBOT {token}'})
            openid = openid_resp.json().get('openid', '')
            
            # 发送私聊消息
            msg_url = f"https://api.sgroup.qq.com/v2/users/{openid}/messages"
            msg_resp = requests.post(
                msg_url,
                headers={
                    'Authorization': f'QQBOT {token}',
                    'Content-Type': 'application/json'
                },
                json={
                    'content': message[:500],  # QQ消息长度限制
                    'msg_type': 0,
                    'msg_seq': 1
                }
            )
            
            if msg_resp.status_code == 200:
                print(f"[通知] QQ消息发送成功: {message[:50]}...")
                self._save_alert_log({
                    'type': 'qq_message',
                    'message': message,
                    'status': 'sent',
                    'timestamp': datetime.now().isoformat()
                })
                return True
            else:
                print(f"[通知] QQ消息发送失败: {msg_resp.text}")
                return False
                
        except Exception as e:
            print(f"[通知] QQ消息发送异常: {e}")
            self._save_alert_log({'type': 'qq_message', 'message': message, 'status': f'error:{e}'})
            return False
    
    def send_email(self, subject: str, body: str, recipients: list = None) -> bool:
        """发送邮件告警"""
        try:
            import smtplib
            from email.mime.text import MIMEText
            
            smtp_server = self.email.get('smtp_server')
            smtp_port = self.email.get('smtp_port', 465)
            username = self.email.get('username')
            password = self.email.get('password')
            
            if not all([smtp_server, username, password]):
                print(f"[通知] 邮件配置不全，记录到日志")
                return False
            
            msg = MIMEText(body, 'html', 'utf-8')
            msg['Subject'] = subject
            msg['From'] = username
            msg['To'] = ', '.join(recipients or [])
            
            with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
                server.login(username, password)
                server.sendmail(username, recipients or [], msg.as_string())
            
            print(f"[通知] 邮件发送成功: {subject}")
            return True
            
        except Exception as e:
            print(f"[通知] 邮件发送失败: {e}")
            return False
    
    def alert(self, alert_type: str, title: str, content: str, urgent: bool = False):
        """统一告警入口"""
        message = f"[{alert_type}] {title}\n{content}"
        
        # 重要告警同时发送QQ和邮件
        if urgent:
            self.send_qq_message(message)
            # self.send_email(f"【重要】{title}", content)
        else:
            # 普通告警只记录日志
            self._save_alert_log({
                'type': alert_type,
                'title': title,
                'content': content,
                'timestamp': datetime.now().isoformat()
            })
            print(f"[告警] {message}")
    
    def _save_alert_log(self, log_entry: dict):
        """保存告警日志"""
        try:
            os.makedirs(os.path.dirname(self.alert_log_file), exist_ok=True)
            
            alerts = []
            if os.path.exists(self.alert_log_file):
                with open(self.alert_log_file, 'r', encoding='utf-8') as f:
                    try:
                        alerts = json.load(f)
                    except json.JSONDecodeError:
                        alerts = []
            
            alerts.append(log_entry)
            # 只保留最近100条
            alerts = alerts[-100:]
            
            with open(self.alert_log_file, 'w', encoding='utf-8') as f:
                json.dump(alerts, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[告警日志] 保存失败: {e}")
