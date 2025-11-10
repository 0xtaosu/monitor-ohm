#!/bin/bash
# OHM Cooler Loans 监控状态查看脚本

echo "======================================"
echo "OHM Cooler Loans 监控状态"
echo "======================================"
echo ""

# 查找运行中的 main.py 进程
PID=$(ps aux | grep "[p]ython.*main.py" | awk '{print $2}')

if [ -z "$PID" ]; then
    echo "❌ 监控未运行"
    echo ""
    echo "使用以下命令启动监控:"
    echo "  ./start.sh"
    exit 1
fi

# 获取进程详细信息
PROCESS_INFO=$(ps -p $PID -o pid,user,%cpu,%mem,etime,command)
RUNTIME=$(ps -p $PID -o etime= | xargs)

echo "✅ 监控正在运行"
echo ""
echo "📊 进程信息:"
echo "  PID:    $PID"
echo "  运行时间: $RUNTIME"
echo ""

# 显示完整进程信息
echo "详细信息:"
echo "$PROCESS_INFO"
echo ""

# 检查日志文件
TODAY=$(date +%Y%m%d)
LOG_FILE="logs/monitor_${TODAY}.log"

if [ -f "$LOG_FILE" ]; then
    echo "📝 今日日志: $LOG_FILE"
    echo ""
    echo "最近 10 行日志:"
    echo "----------------------------------------"
    tail -n 10 "$LOG_FILE"
    echo "----------------------------------------"
    echo ""
    echo "查看完整日志: tail -f $LOG_FILE"
else
    echo "⚠️  未找到今日日志文件"
fi

# 检查数据文件
DATA_FILES=$(ls -t data/*.csv 2>/dev/null | head -1)
if [ ! -z "$DATA_FILES" ]; then
    echo ""
    echo "💾 最新数据文件: $DATA_FILES"
    RECORD_COUNT=$(wc -l < "$DATA_FILES" | xargs)
    echo "  记录数: $RECORD_COUNT"
fi

echo ""
echo "======================================"
echo "管理命令:"
echo "  查看日志: tail -f $LOG_FILE"
echo "  停止监控: ./stop.sh"
echo "======================================"

