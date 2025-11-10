# -*- coding: utf-8 -*-
"""
OHM Cooler Loans 监控配置文件
复制此文件并根据需要修改配置
"""

# ============================================================
# 合约配置
# ============================================================

# Cooler Loans 合约地址
COOLER_CONTRACT = '0xdb591Ea2e5Db886dA872654D58f6cc584b68e7cC'

# 要监控的账户地址
ACCOUNT_ADDRESS = '0x5FFa3e08CC2424B8C9955f8757B0A6d6499A60D9'

# 链 ID (1 = Ethereum 主网)
CHAIN_ID = 1

# RPC 节点 URL
# 免费节点可能有速率限制，建议使用 Infura、Alchemy 等服务
RPC_URL = 'https://eth.llamarpc.com'
# RPC_URL = 'https://mainnet.infura.io/v3/YOUR_PROJECT_ID'
# RPC_URL = 'https://eth-mainnet.g.alchemy.com/v2/YOUR_API_KEY'

# ============================================================
# 监控配置
# ============================================================

# 监控间隔（秒）
INTERVAL_SECONDS = 3600  # 1小时

# ============================================================
# Telegram 配置（可选）
# ============================================================

# 是否启用 Telegram 通知
ENABLE_TELEGRAM = False

# Telegram Bot Token（从 @BotFather 获取）
TELEGRAM_BOT_TOKEN = ''

# Telegram Chat IDs（可以是多个）
TELEGRAM_CHAT_IDS = []

# 示例：
TELEGRAM_BOT_TOKEN = "8480485644:AAFePBkGME1Cm5Qw-tCXqMBHAzonxoGHMYg"  # 填入你的 Bot Token，例如: "1234567890:ABCdefGHIjklMNOpqrsTUVwxyz"
TELEGRAM_CHAT_IDS = [-1002977436578]  # 填入 Chat ID 列表，例如: ["123456789", "987654321"]
ENABLE_TELEGRAM = True # 启用 Telegram 通知


# ============================================================
# 告警阈值配置（已简化，专注核心风险指标）
# ============================================================
# 变化检测已移除，改为直接监控风险距离和健康因子的绝对值
# 详细阈值配置见下方 "风险比率阈值" 部分

# ============================================================
# Cooler Loans 协议参数（来自官方文档）
# https://docs.olympusdao.finance/main/overview/cooler-loans
# ============================================================

# 年化利率（固定 0.5% APR）
ANNUAL_INTEREST_RATE = 0.005

# 最小债务金额（1000 USDS）
# 债务必须 >= 1000 USDS 或完全还清
MIN_DEBT_AMOUNT = 1000

# ============================================================
# 风险比率阈值（清算风控核心指标）
# riskRatio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount
# ============================================================

# 安全阈值：风险距离 > 5%
RISK_RATIO_SAFE = 0.05

# 关注阈值：风险距离 3-5%
RISK_RATIO_WARNING = 0.03

# 临界阈值：风险距离 < 3% 或 <= 0 表示可清算
RISK_RATIO_CRITICAL = 0.00

# 健康因子阈值
HEALTH_FACTOR_CRITICAL = 1.0  # <= 1.0 可清算
HEALTH_FACTOR_WARNING = 1.05  # <= 1.05 高风险预警

