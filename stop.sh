#!/bin/bash
# OHM Cooler Loans 监控停止脚本

echo "======================================"
echo "停止 OHM Cooler Loans 监控"
echo "======================================"
echo ""

# 查找运行中的 main.py 进程
PID=$(ps aux | grep "[p]ython.*main.py" | awk '{print $2}')

if [ -z "$PID" ]; then
    echo "❌ 未找到运行中的监控进程"
    exit 1
fi

echo "📍 找到进程 PID: $PID"
echo "⏹️  正在停止..."

# 尝试优雅地停止进程
kill $PID

# 等待进程结束
sleep 2

# 检查进程是否已停止
if ps -p $PID > /dev/null 2>&1; then
    echo "⚠️  进程未响应，强制停止..."
    kill -9 $PID
    sleep 1
fi

# 再次检查
if ps -p $PID > /dev/null 2>&1; then
    echo "❌ 停止失败，进程 $PID 仍在运行"
    exit 1
else
    echo "✅ 监控已停止"
    exit 0
fi

