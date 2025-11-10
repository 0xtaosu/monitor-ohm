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
python3 main.py

