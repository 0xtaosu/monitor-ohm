#!/bin/bash
# 手动发送一次监控报告

echo "======================================"
echo "发送即时监控报告到 Telegram"
echo "======================================"
echo ""

cd "$(dirname "$0")"

python3 -c "
from main import *
from web3 import Web3

print('正在获取监控数据...')

# 初始化 Web3
w3 = init_web3()

# 获取监控数据（静默模式）
import sys
from io import StringIO
old_stdout = sys.stdout
sys.stdout = StringIO()

metrics = monitor_once(w3)

sys.stdout = old_stdout

print('✅ 数据获取成功')
print()

# 生成并发送消息
if ENABLE_TELEGRAM:
    msg = generate_status_message('daily', metrics=metrics)
    send_telegram_message(msg)
    print('✅ 监控报告已发送到 Telegram')
else:
    print('❌ Telegram 未启用，无法发送')
    print()
    print('请在 config.py 中启用 Telegram 通知')
"

