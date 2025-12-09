#!/bin/bash
# OHM Cooler Loans 监控启动脚本

echo "=========================================="
echo "OHM Cooler Loans 监控脚本"
echo "=========================================="

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 Python 3"
    exit 1
fi

echo "✓ Python 版本: $(python3 --version)"

# 检查依赖
if ! python3 -c "import web3" 2>/dev/null; then
    echo "正在安装依赖..."
    pip3 install -r requirements.txt
fi

echo "✓ 依赖检查完成"
echo ""

# 运行监控脚本
echo "启动监控..."
# 检查是否已在运行
PID=$(ps aux | grep "[p]ython.*main.py" | awk '{print $2}')
if [ -n "$PID" ]; then
    echo "⚠️  监控似乎已经在运行 (PID: $PID)"
    echo "请先停止现有进程 (./stop.sh) 后再启动"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 运行监控脚本
echo "启动监控..."
nohup python3 main.py > logs/monitor.log 2>&1 &

echo "✅ 监控已在后台启动 (PID: $!)"
echo "📄 日志输出: logs/monitor.log"

