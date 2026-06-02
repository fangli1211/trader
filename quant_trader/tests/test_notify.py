"""
通知模块单元测试
"""
import sys, os
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from notify.notifier import Notifier
import tempfile


def test_notifier_init():
    print("[1/7] test_notifier_init...")
    notifier = Notifier()
    assert notifier.config == {}
    assert notifier.qqbot == {}
    assert notifier.email == {}
    print("  ✅")


def test_custom_config():
    print("[2/7] test_custom_config...")
    config = {
        'qqbot': {'appid': '123', 'secret': 'abc', 'user_id': '456'},
        'email': {'smtp_server': 'smtp.qq.com', 'username': 'test@qq.com', 'password': 'pwd'},
        'alert_log_file': '/tmp/test_alerts.json'
    }
    notifier = Notifier(config)
    assert notifier.qqbot['appid'] == '123'
    assert notifier.email['smtp_server'] == 'smtp.qq.com'
    print("  ✅")


def test_alert_logging():
    print("[3/7] test_alert_logging...")
    log_file = '/tmp/test_quant_alerts.json'
    notifier = Notifier({'alert_log_file': log_file})
    
    # 普通告警（配置不全，走日志）
    result = notifier.alert('TEST', '测试标题', '测试内容')
    assert result is None  # alert() 返回 None
    
    # 检查日志文件
    with open(log_file, 'r', encoding='utf-8') as f:
        logs = json.load(f)
    assert len(logs) > 0
    assert logs[-1]['title'] == '测试标题'
    assert logs[-1]['type'] == 'TEST'
    
    # 清理
    os.remove(log_file)
    print("  ✅")


def test_save_alert_log():
    print("[4/7] test_save_alert_log...")
    log_file = '/tmp/test_quant_alerts2.json'
    notifier = Notifier({'alert_log_file': log_file})
    
    notifier._save_alert_log({'type': 'test', 'message': 'hello'})
    
    with open(log_file, 'r', encoding='utf-8') as f:
        logs = json.load(f)
    assert len(logs) == 1
    assert logs[0]['message'] == 'hello'
    
    os.remove(log_file)
    print("  ✅")


def test_save_alert_log_persists():
    print("[5/7] test_save_alert_log_persists...")
    log_file = '/tmp/test_quant_alerts3.json'
    notifier = Notifier({'alert_log_file': log_file})
    
    notifier._save_alert_log({'type': 'test1'})
    notifier._save_alert_log({'type': 'test2'})
    
    with open(log_file, 'r', encoding='utf-8') as f:
        logs = json.load(f)
    assert len(logs) == 2
    assert logs[0]['type'] == 'test1'
    assert logs[1]['type'] == 'test2'
    
    os.remove(log_file)
    print("  ✅")


def test_save_alert_log_limited():
    print("[6/7] test_save_alert_log_limited...")
    log_file = '/tmp/test_quant_alerts4.json'
    notifier = Notifier({'alert_log_file': log_file})
    
    # 写入150条，应该只保留最近100条
    for i in range(150):
        notifier._save_alert_log({'type': f'test_{i}'})
    
    with open(log_file, 'r', encoding='utf-8') as f:
        logs = json.load(f)
    assert len(logs) == 100  # 最多保留100条
    assert logs[0]['type'] == 'test_50'  # 第50条开始保留
    assert logs[-1]['type'] == 'test_149'
    
    os.remove(log_file)
    print("  ✅")


def test_alert_format():
    print("[7/7] test_alert_format...")
    log_file = '/tmp/test_quant_alerts5.json'
    notifier = Notifier({'alert_log_file': log_file})
    
    notifier.alert('STOCK_ALERT', '股票告警', '000001.SZ 跌破均线')
    
    with open(log_file, 'r', encoding='utf-8') as f:
        logs = json.load(f)
    
    log = logs[-1]
    assert log['type'] == 'STOCK_ALERT'
    assert log['title'] == '股票告警'
    assert log['content'] == '000001.SZ 跌破均线'
    assert 'timestamp' in log
    
    os.remove(log_file)
    print("  ✅")


if __name__ == '__main__':
    print("=" * 60)
    print("通知模块单元测试")
    print("=" * 60)
    test_notifier_init()
    test_custom_config()
    test_alert_logging()
    test_save_alert_log()
    test_save_alert_log_persists()
    test_save_alert_log_limited()
    test_alert_format()
    print("\n" + "=" * 60)
    print("全部测试通过!")
    print("=" * 60)
