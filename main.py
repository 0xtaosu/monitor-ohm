#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OHM Cooler Loans 监控脚本
监控 Ethereum 上的 Cooler Loans 合约
"""

import os
import sys
import time
import logging
import csv
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from pathlib import Path

from web3 import Web3
from web3.exceptions import ContractLogicError

# 尝试导入配置文件
try:
    import config
    CONFIG_FILE_EXISTS = True
except ImportError:
    CONFIG_FILE_EXISTS = False
    config = None

# ============================================================
# 配置项（如果没有 config.py，使用这些默认值）
# ============================================================

# 合约配置
COOLER_CONTRACT = getattr(config, 'COOLER_CONTRACT', '0xdb591Ea2e5Db886dA872654D58f6cc584b68e7cC')
ACCOUNT_ADDRESS = getattr(config, 'ACCOUNT_ADDRESS', '0x5FFa3e08CC2424B8C9955f8757B0A6d6499A60D9')
CHAIN_ID = getattr(config, 'CHAIN_ID', 1)  # Ethereum 主网
RPC_URL = getattr(config, 'RPC_URL', 'https://eth.llamarpc.com')  # 免费 RPC 节点

# 监控配置
INTERVAL_SECONDS = getattr(config, 'INTERVAL_SECONDS', 300)  # 5分钟（根据风控需求）

# Telegram 配置（可选）
ENABLE_TELEGRAM = getattr(config, 'ENABLE_TELEGRAM', False)
TELEGRAM_BOT_TOKEN = getattr(config, 'TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_IDS = getattr(config, 'TELEGRAM_CHAT_IDS', [])

# 阈值配置（简化，专注核心风险指标）
# 变化检测已移除，改为直接监控风险距离和健康因子的绝对值

# Cooler Loans 协议参数（来自官方文档）
ANNUAL_INTEREST_RATE = getattr(config, 'ANNUAL_INTEREST_RATE', 0.005)  # 0.5% APR
MIN_DEBT_AMOUNT = getattr(config, 'MIN_DEBT_AMOUNT', 1000)  # 最小债务 1000 USDS

# 风险比率阈值 (风控核心指标)
# riskRatio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount
RISK_RATIO_SAFE = getattr(config, 'RISK_RATIO_SAFE', 0.05)  # > 5% 安全
RISK_RATIO_WARNING = getattr(config, 'RISK_RATIO_WARNING', 0.03)  # 3-5% 关注
RISK_RATIO_CRITICAL = getattr(config, 'RISK_RATIO_CRITICAL', 0.00)  # < 3% 高风险

# 健康因子阈值
HEALTH_FACTOR_CRITICAL = getattr(config, 'HEALTH_FACTOR_CRITICAL', 1.0)  # <= 1.0 可清算
HEALTH_FACTOR_WARNING = getattr(config, 'HEALTH_FACTOR_WARNING', 1.05)  # <= 1.05 高风险预警

# ============================================================
# Cooler Loans 合约 ABI（accountPosition 方法）
# ============================================================
COOLER_ABI = [
    {
        "inputs": [{"internalType": "address", "name": "account", "type": "address"}],
        "name": "accountPosition",
        "outputs": [
            {
                "components": [
                    {"internalType": "uint256", "name": "collateral", "type": "uint256"},
                    {"internalType": "uint256", "name": "currentDebt", "type": "uint256"},
                    {"internalType": "uint256", "name": "maxOriginationDebtAmount", "type": "uint256"},
                    {"internalType": "uint256", "name": "liquidationDebtAmount", "type": "uint256"},
                    {"internalType": "uint256", "name": "healthFactor", "type": "uint256"},
                    {"internalType": "uint256", "name": "totalDelegated", "type": "uint256"},
                    {"internalType": "uint256", "name": "numDelegateAddresses", "type": "uint256"},
                    {"internalType": "uint256", "name": "reserved", "type": "uint256"},
                    {"internalType": "uint256", "name": "maxDelegateAddresses", "type": "uint256"}
                ],
                "internalType": "struct AccountPosition",
                "name": "position",
                "type": "tuple"
            }
        ],
        "stateMutability": "view",
        "type": "function"
    }
]

# ============================================================
# 日志和数据目录
# ============================================================
LOGS_DIR = Path('logs')
DATA_DIR = Path('data')
LOGS_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)

# 设置日志
today = datetime.now().strftime('%Y%m%d')
log_file = LOGS_DIR / f'monitor_{today}.log'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ============================================================
# Telegram 通知
# ============================================================

telegram_bot = None
last_daily_report_date = None

# 北京时区 (UTC+8)
BEIJING_TZ = timezone(timedelta(hours=8))

def get_beijing_time() -> datetime:
    """获取当前北京时间"""
    return datetime.now(BEIJING_TZ)

if ENABLE_TELEGRAM and TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_IDS:
    try:
        import telegram
        from telegram import Bot
        from telegram.error import TelegramError
        import asyncio
        
        # 检查是否是异步版本（v20+）
        is_async_version = hasattr(telegram, '__version__') and int(telegram.__version__.split('.')[0]) >= 20
        
        if is_async_version:
            # 新版本使用异步 API
            logger.info("检测到 python-telegram-bot v20+，使用异步模式")
            telegram_bot = Bot(token=TELEGRAM_BOT_TOKEN)
        else:
            # 旧版本使用同步 API
            logger.info("检测到 python-telegram-bot v13，使用同步模式")
            telegram_bot = Bot(token=TELEGRAM_BOT_TOKEN)
        
        logger.info("Telegram Bot 初始化成功")
    except ImportError:
        logger.warning("未安装 python-telegram-bot，Telegram 通知功能不可用")
        ENABLE_TELEGRAM = False
        is_async_version = False
    except Exception as e:
        logger.error(f"Telegram Bot 初始化失败: {e}")
        ENABLE_TELEGRAM = False
        is_async_version = False
else:
    ENABLE_TELEGRAM = False
    is_async_version = False

def send_telegram_message(message: str, silent: bool = False):
    """发送 Telegram 消息到所有配置的 Chat ID"""
    if not ENABLE_TELEGRAM or not telegram_bot:
        return
    
    for chat_id in TELEGRAM_CHAT_IDS:
        try:
            if is_async_version:
                # 异步版本需要使用 asyncio
                import asyncio
                asyncio.run(telegram_bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode='HTML',
                    disable_notification=silent
                ))
            else:
                # 同步版本直接调用
                telegram_bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode='HTML',
                    disable_notification=silent
                )
            logger.info(f"Telegram 消息已发送到 {chat_id}")
        except Exception as e:
            logger.error(f"发送 Telegram 消息失败 ({chat_id}): {e}")

def generate_status_message(
    message_type: str,  # 'startup', 'daily', 'alert'
    metrics: Dict[str, Any] = None,
    warnings: list = None,
    chain: str = None
) -> str:
    """
    生成统一格式的状态消息
    
    参数:
        message_type: 消息类型 ('startup', 'daily', 'alert')
        metrics: 监控指标数据
        warnings: 告警原因列表（仅用于 alert）
        chain: 链名称（仅用于 startup）
    """
    # 消息标题
    if message_type == 'startup':
        title = "🚀 <b>监控已启动</b>"
        status_emoji = "✅"
    elif message_type == 'daily':
        title = "📊 <b>每日监控报告</b>"
        status_emoji = "📊"
    else:  # alert
        risk_level = metrics.get('risk_assessment', {}).get('level', 'unknown') if metrics else 'unknown'
        alert_emoji = "⚠️" if risk_level == 'liquidatable' else "🔴" if risk_level == 'high_risk' else "🟡"
        title = f"{alert_emoji} <b>风险告警</b>"
        status_emoji = alert_emoji
    
    # 消息头部
    # 使用北京时间显示
    beijing_now = get_beijing_time()
    message = f"""{title}

⏰ {beijing_now.strftime('%Y-%m-%d %H:%M:%S')} (北京时间)
OHM Cooler Loans
📍 账户: <code>{ACCOUNT_ADDRESS[:8]}...</code>"""
    
    # 启动通知
    if message_type == 'startup':
        message += f"""
🔗 链: {chain}
⏱️ 监控间隔: {INTERVAL_SECONDS // 60} 分钟"""
        
        # 如果有监控数据，显示完整数据
        if metrics:
            # 继续显示完整监控数据（与每日报告相同）
            pass  # 不 return，继续执行下面的通用内容
        else:
            # 没有数据时只显示配置信息
            message += """

<b>风控阈值:</b>
• 🟢 安全: 风险距离 &gt; 5%
• 🟡 关注: 风险距离 3-5%
• 🔴 高风险: 风险距离 &lt; 3%
• ⚠️ 可清算: 风险距离 ≤ 0% 或健康因子 ≤ 1.0

监控已启动，将每日 09:00 发送报告"""
            return message
    
    # 以下是每日报告和告警的通用内容
    if not metrics:
        return message
    
    # 告警原因（仅告警消息）
    if message_type == 'alert' and warnings:
        message += "\n\n<b>⚠️ 告警原因:</b>\n"
        for warning in warnings:
            message += f"• {warning}\n"
    
    # 核心数据
    risk_ratio = metrics.get('risk_ratio', 0)
    health_factor = metrics.get('health_factor', float('inf'))
    current_debt = metrics.get('current_debt', 0)
    liquidation_debt = metrics.get('liquidation_debt', 0)
    
    level_emoji_map = {'safe': '🟢', 'attention': '🟡', 'high_risk': '🔴', 'liquidatable': '⚠️'}
    level_text_map = {'safe': '安全', 'attention': '需要关注', 'high_risk': '高风险', 'liquidatable': '可清算状态'}
    risk_level = metrics.get('risk_assessment', {}).get('level', 'unknown')
    
    message += f"""

<b>💎 抵押品:</b>
• 数量: {metrics['collateral']:.4f} gOHM
• 价值: ${metrics['collateral_value']:,.2f}
• 价格: ${metrics['gohm_price']:,.2f} / gOHM

<b>💰 债务:</b>
• 当前债务: ${current_debt:,.2f} USDS
• 清算阈值: ${liquidation_debt:,.2f} USDS
• 最大可借: ${metrics['max_origination_debt']:,.2f} USDS

<b>🎯 风险指标:</b>
• 风险距离: {risk_ratio*100:.2f}% {level_emoji_map.get(risk_level, '❓')}
• 健康因子: {health_factor:.4f}
• 风险等级: {level_emoji_map.get(risk_level, '❓')} {level_text_map.get(risk_level, '未知')}"""
    
    # 利息估算
    if current_debt > 0:
        daily_interest = calculate_daily_interest(current_debt)
        weekly_interest = calculate_estimated_interest(current_debt, 7)
        monthly_interest = calculate_estimated_interest(current_debt, 30)
        message += f"""

<b>💵 利息估算 (0.5% APR):</b>
• 每日: ${daily_interest:.4f} USDS
• 每周: ${weekly_interest:.4f} USDS
• 月度: ${monthly_interest:.2f} USDS"""
    
    # 操作建议
    action_suggestions = metrics.get('action_suggestions', [])
    if action_suggestions:
        message += "\n\n<b>💡 操作建议:</b>\n"
        for suggestion in action_suggestions:
            # 清理emoji
            clean = suggestion.replace('🚨 ', '').replace('⚠️ ', '').replace('💡 ', '').replace('🔴 ', '').replace('🟡 ', '')
            message += f"• {clean}\n"
    
    return message

def send_startup_notification(account: str, chain: str):
    """发送启动通知"""
    message = generate_status_message('startup', chain=chain)
    send_telegram_message(message)

def send_daily_report(metrics: Dict[str, Any]):
    """发送每日报告"""
    message = generate_status_message('daily', metrics=metrics)
    send_telegram_message(message)

def send_alert(metrics: Dict[str, Any], warnings: list):
    """发送告警消息"""
    message = generate_status_message('alert', metrics=metrics, warnings=warnings)
    send_telegram_message(message)

# ============================================================
# Web3 和合约交互
# ============================================================

def init_web3() -> Web3:
    """初始化 Web3 连接"""
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    
    if not w3.is_connected():
        raise Exception("无法连接到以太坊节点")
    
    logger.info(f"✓ 已连接到以太坊节点: {RPC_URL}")
    logger.info(f"✓ Chain ID: {w3.eth.chain_id}")
    logger.info(f"✓ 最新区块: {w3.eth.block_number}")
    
    return w3

def get_account_position(w3: Web3, contract_address: str, account_address: str) -> Dict[str, Any]:
    """
    获取账户在 Cooler Loans 中的仓位
    
    返回:
        {
            'collateral': 抵押品数量 (gOHM),
            'currentDebt': 当前债务 (USDS),
            'maxOriginationDebtAmount': 最大可借金额 (USDS),
            'liquidationDebtAmount': 清算债务金额 (USDS),
            'healthFactor': 健康因子,
            'totalDelegated': 总委托数量,
            'numDelegateAddresses': 委托地址数量,
            'maxDelegateAddresses': 最大委托地址数量
        }
    """
    contract = w3.eth.contract(address=Web3.to_checksum_address(contract_address), abi=COOLER_ABI)
    
    try:
        # 调用 accountPosition 方法
        result = contract.functions.accountPosition(Web3.to_checksum_address(account_address)).call()
        
        # 转换单位 (18 decimals)
        WAD = 1e18
        
        # 正确的字段映射顺序（基于实际合约返回值验证）：
        # result[0] = collateral ≈ 18.57 gOHM ✓
        # result[1] = currentDebt ≈ 50,217.70 USDS ✓
        # result[2] = maxOriginationDebtAmount ≈ 55,261.01 USDS ✓
        # result[3] = liquidationDebtAmount ≈ 55,813.62 USDS ✓
        # result[4] = healthFactor ≈ 1.1114 ✓
        # result[5] = totalDelegated ≈ 2,704.11 gOHM ✓
        # result[6] = numDelegateAddresses
        # result[7] = (reserved)
        # result[8] = maxDelegateAddresses
        
        return {
            'collateral': result[0] / WAD,
            'currentDebt': result[1] / WAD,
            'maxOriginationDebtAmount': result[2] / WAD,
            'liquidationDebtAmount': result[3] / WAD,
            'healthFactor': result[4] / WAD,
            'totalDelegated': result[5] / WAD,
            'numDelegateAddresses': result[6],
            'maxDelegateAddresses': result[8]  # result[7] 跳过
        }
    
    except ContractLogicError as e:
        logger.error(f"合约调用失败: {e}")
        raise
    except Exception as e:
        logger.error(f"获取账户仓位失败: {e}")
        raise

def get_gohm_price() -> float:
    """
    从 CoinGecko 获取 gOHM 价格
    """
    try:
        import requests
        response = requests.get('https://api.coingecko.com/api/v3/simple/price?ids=governance-ohm&vs_currencies=usd', timeout=10)
        data = response.json()
        price = data.get('governance-ohm', {}).get('usd', 0)
        return float(price)
    except Exception as e:
        logger.warning(f"获取 gOHM 价格失败: {e}，使用默认价格 3000")
        return 3000.0  # 默认价格

def calculate_daily_interest(debt: float) -> float:
    """计算每日应付利息"""
    return debt * ANNUAL_INTEREST_RATE / 365

def calculate_estimated_interest(debt: float, days: int) -> float:
    """计算指定天数的累积利息"""
    return debt * ANNUAL_INTEREST_RATE * days / 365

def calculate_risk_ratio(liquidation_debt: float, current_debt: float) -> float:
    """
    计算风险比率（核心风控指标）
    riskRatio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount
    
    返回值含义：
    - > 0.05 (5%): 安全
    - 0.03 - 0.05: 需要关注
    - 0 - 0.03: 高风险，即将清算
    - <= 0: 可清算状态
    """
    if liquidation_debt <= 0:
        return 0
    return (liquidation_debt - current_debt) / liquidation_debt

def generate_action_suggestions(metrics: Dict[str, Any]) -> list:
    """
    生成操作建议（还债或增加抵押）
    """
    suggestions = []
    
    current_debt = metrics.get('current_debt', 0)
    liquidation_debt = metrics.get('liquidation_debt', 0)
    risk_ratio = metrics.get('risk_ratio', 0)
    health_factor = metrics.get('health_factor', float('inf'))
    
    if current_debt <= 0:
        return []
    
    # 根据风险比率提供建议
    if risk_ratio <= 0:
        # 可清算状态
        debt_to_repay = current_debt - liquidation_debt * 0.95  # 降到安全水平
        suggestions.append(f"🚨 紧急！已满足清算条件")
        suggestions.append(f"📍 立即还债至少 ${debt_to_repay:,.2f} USDS")
        
    elif risk_ratio <= RISK_RATIO_WARNING:
        # 高风险（< 3%）
        safe_debt = liquidation_debt * 0.95  # 目标是95%安全水平
        debt_to_repay = current_debt - safe_debt
        suggestions.append(f"🔴 高风险！距离清算仅 {risk_ratio*100:.2f}%")
        suggestions.append(f"📍 建议还债 ${debt_to_repay:,.2f} USDS 至安全水平")
        
    elif risk_ratio <= RISK_RATIO_SAFE:
        # 需要关注（3-5%）
        suggestions.append(f"🟡 需要关注：距离清算 {risk_ratio*100:.2f}%")
        suggestions.append(f"💡 建议适当还债或增加抵押以提高安全边际")
    
    # 健康因子额外检查
    if health_factor <= HEALTH_FACTOR_CRITICAL:
        suggestions.append(f"⚠️ 健康因子 {health_factor:.4f} <= 1.0，可清算状态！")
    elif health_factor <= HEALTH_FACTOR_WARNING:
        suggestions.append(f"⚠️ 健康因子 {health_factor:.4f} 过低，建议立即处理")
    
    return suggestions

def assess_risk_level(metrics: Dict[str, Any]) -> Dict[str, Any]:
    """
    评估仓位风险等级 - 基于 riskRatio 和 healthFactor
    
    返回:
        {
            'level': 'safe'|'attention'|'high_risk'|'liquidatable',
            'score': 0-100,
            'reasons': [原因列表]
        }
    """
    risk_ratio = metrics.get('risk_ratio', 0)
    health_factor = metrics.get('health_factor', float('inf'))
    current_debt = metrics.get('current_debt', 0)
    liquidation_debt = metrics.get('liquidation_debt', 0)
    
    reasons = []
    level = 'safe'
    
    # *** 核心指标：risk_ratio ***
    if risk_ratio <= 0 or health_factor <= HEALTH_FACTOR_CRITICAL:
        # ⚠️ 可清算状态
        level = 'liquidatable'
        reasons.append(f"⚠️ 可清算状态！")
        reasons.append(f"   风险距离: {risk_ratio*100:.2f}%，健康因子: {health_factor:.4f}")
        reasons.append(f"   当前债务: ${current_debt:,.2f}，清算阈值: ${liquidation_debt:,.2f}")
        
    elif risk_ratio <= RISK_RATIO_WARNING or health_factor <= HEALTH_FACTOR_WARNING:
        # 🔴 高风险 (距离清算 < 3%)
        level = 'high_risk'
        reasons.append(f"🔴 高风险！距离清算线 {risk_ratio*100:.2f}%")
        reasons.append(f"   健康因子: {health_factor:.4f}")
        if risk_ratio <= RISK_RATIO_WARNING:
            reasons.append(f"   即将触发清算，请立即处理！")
        
    elif risk_ratio <= RISK_RATIO_SAFE:
        # 🟡 需要关注 (距离清算 3-5%)
        level = 'attention'
        reasons.append(f"🟡 需要关注：距离清算线 {risk_ratio*100:.2f}%")
        reasons.append(f"   健康因子: {health_factor:.4f}")
        reasons.append(f"   风险正在上升，建议提前采取措施")
        
    else:
        # 🟢 安全 (距离清算 > 5%)
        level = 'safe'
        reasons.append(f"🟢 安全：距离清算线 {risk_ratio*100:.2f}%")
        reasons.append(f"   健康因子: {health_factor:.4f}")
    
    # 利息信息
    if current_debt > 0:
        daily_interest = calculate_daily_interest(current_debt)
        monthly_interest = calculate_estimated_interest(current_debt, 30)
        reasons.append(f"ℹ️ 每日利息 ${daily_interest:.4f}，月利息 ${monthly_interest:.2f}")
    
    return {
        'level': level,
        'reasons': reasons
    }

# ============================================================
# 数据处理和保存
# ============================================================

previous_metrics = None

def save_to_csv(metrics: Dict[str, Any]):
    """保存数据到 CSV"""
    today = datetime.now().strftime('%Y%m%d')
    csv_file = DATA_DIR / f'cooler_loans_{today}.csv'
    
    # 检查文件是否存在，决定是否写入表头
    file_exists = csv_file.exists()
    
    # 计算利息
    daily_interest = calculate_daily_interest(metrics['current_debt']) if metrics['current_debt'] > 0 else 0
    monthly_interest = calculate_estimated_interest(metrics['current_debt'], 30) if metrics['current_debt'] > 0 else 0
    
    with open(csv_file, 'a', newline='', encoding='utf-8') as f:
        fieldnames = [
            'timestamp', 'account', 'collateral', 'collateral_value', 'gohm_price',
            'current_debt', 'liquidation_debt', 'max_origination_debt',
            'risk_ratio', 'health_factor',
            'daily_interest', 'monthly_interest', 'risk_level'
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        
        if not file_exists:
            writer.writeheader()
        
        writer.writerow({
            'timestamp': metrics['timestamp'],
            'account': ACCOUNT_ADDRESS,
            'collateral': f"{metrics['collateral']:.6f}",
            'collateral_value': f"{metrics['collateral_value']:.2f}",
            'gohm_price': f"{metrics['gohm_price']:.2f}",
            'current_debt': f"{metrics['current_debt']:.2f}",
            'liquidation_debt': f"{metrics['liquidation_debt']:.2f}",
            'max_origination_debt': f"{metrics['max_origination_debt']:.2f}",
            'risk_ratio': f"{metrics.get('risk_ratio', 0):.6f}",
            'health_factor': f"{metrics['health_factor']:.6f}",
            'daily_interest': f"{daily_interest:.4f}",
            'monthly_interest': f"{monthly_interest:.2f}",
            'risk_level': metrics.get('risk_level', 'unknown')
        })
    
    logger.info(f"数据已保存到: {csv_file}")

# 变化检测功能已移除，专注于核心风险指标的绝对值监控

# ============================================================
# 主监控逻辑
# ============================================================

def print_metrics(metrics: Dict[str, Any]):
    """打印监控数据"""
    print("\n" + "=" * 75)
    print(f"监控时间: {metrics['timestamp']}")
    print("=" * 75)
    print(f"账户: {ACCOUNT_ADDRESS}")
    
    # 抵押品信息
    print(f"\n💎 抵押品信息:")
    print(f"  └─ 数量: {metrics['collateral']:.4f} gOHM")
    print(f"  └─ 价值: ${metrics['collateral_value']:,.2f} USD")
    print(f"  └─ gOHM 价格: ${metrics['gohm_price']:,.2f}")
    
    # 债务信息
    print(f"\n💰 债务信息:")
    print(f"  └─ 当前债务: ${metrics['current_debt']:,.2f} USDS")
    print(f"  └─ 最大可借: ${metrics['max_origination_debt']:,.2f} USDS")
    print(f"  └─ 清算债务: ${metrics['liquidation_debt']:,.2f} USDS")
    
    # *** 核心风控指标 ***
    print(f"\n🎯 风控核心指标:")
    current_debt = metrics.get('current_debt', 0)
    liquidation_debt = metrics.get('liquidation_debt', 0)
    risk_ratio = metrics.get('risk_ratio', 0)
    health_factor = metrics.get('health_factor', float('inf'))
    
    print(f"  └─ 当前债务: ${current_debt:,.2f} USDS")
    print(f"  └─ 清算阈值: ${liquidation_debt:,.2f} USDS")
    print(f"  └─ 健康因子: {health_factor:.4f}")
    
    # 风险距离显示
    risk_status = "⚠️ 可清算" if risk_ratio <= 0 else \
                  "🔴 高风险" if risk_ratio <= RISK_RATIO_WARNING else \
                  "🟡 需要关注" if risk_ratio <= RISK_RATIO_SAFE else \
                  "🟢 安全"
    print(f"  └─ 风险距离: {risk_ratio*100:.2f}% {risk_status}")
    
    if risk_ratio <= 0:
        print(f"     ⚠️ 已达到清算条件！")
    elif risk_ratio <= RISK_RATIO_WARNING:
        print(f"     🔴 即将触发清算！请立即处理")
    elif risk_ratio <= RISK_RATIO_SAFE:
        print(f"     🟡 风险正在上升，建议提前采取措施")
    
    # 利息估算
    if metrics['current_debt'] > 0:
        daily_interest = calculate_daily_interest(metrics['current_debt'])
        weekly_interest = calculate_estimated_interest(metrics['current_debt'], 7)
        monthly_interest = calculate_estimated_interest(metrics['current_debt'], 30)
        print(f"\n💵 利息估算 (0.5% APR):")
        print(f"  └─ 每日利息: ${daily_interest:.4f} USDS")
        print(f"  └─ 每周利息: ${weekly_interest:.4f} USDS")
        print(f"  └─ 每月利息: ${monthly_interest:.2f} USDS")
    
    # 风险评估
    print(f"\n📊 风险评估:")
    risk_assessment = metrics.get('risk_assessment', {})
    level = risk_assessment.get('level', 'unknown')
    
    level_emoji = {
        'safe': '🟢',
        'attention': '🟡',
        'high_risk': '🔴',
        'liquidatable': '⚠️'
    }
    level_text = {
        'safe': '安全',
        'attention': '需要关注',
        'high_risk': '高风险',
        'liquidatable': '可清算状态'
    }
    
    print(f"  └─ 风险等级: {level_emoji.get(level, '❓')} {level_text.get(level, '未知')}")
    
    # 显示风险详情
    reasons = risk_assessment.get('reasons', [])
    if reasons:
        print(f"\n  详情:")
        for reason in reasons:
            print(f"    {reason}")
    
    # 显示操作建议
    action_suggestions = metrics.get('action_suggestions', [])
    if action_suggestions:
        print(f"\n💡 操作建议:")
        for suggestion in action_suggestions:
            print(f"  {suggestion}")
    
    print("=" * 75 + "\n")

def monitor_once(w3: Web3) -> Dict[str, Any]:
    """执行一次监控"""
    global previous_metrics, last_daily_report_date
    
    # 获取账户仓位
    position = get_account_position(w3, COOLER_CONTRACT, ACCOUNT_ADDRESS)
    
    # 获取 gOHM 价格
    gohm_price = get_gohm_price()
    
    # 计算抵押品价值
    collateral_value = position['collateral'] * gohm_price
    
    # 计算风险比率（核心风控指标）
    risk_ratio = calculate_risk_ratio(position['liquidationDebtAmount'], position['currentDebt'])
    
    metrics = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'collateral': position['collateral'],
        'collateral_value': collateral_value,
        'current_debt': position['currentDebt'],
        'max_origination_debt': position['maxOriginationDebtAmount'],
        'liquidation_debt': position['liquidationDebtAmount'],
        'risk_ratio': risk_ratio,  # 核心：风险距离
        'health_factor': position['healthFactor'],
        'gohm_price': gohm_price
    }
    
    # 风险评估
    risk_assessment = assess_risk_level(metrics)
    metrics['risk_assessment'] = risk_assessment
    metrics['risk_level'] = risk_assessment['level']
    
    # 生成操作建议
    action_suggestions = generate_action_suggestions(metrics)
    metrics['action_suggestions'] = action_suggestions
    
    # 打印数据
    print_metrics(metrics)
    
    # 保存到 CSV
    save_to_csv(metrics)
    
    # 检查风险等级并发送告警
    warnings = []
    
    # 只在风险等级为 high_risk 或 liquidatable 时发送告警
    if risk_assessment['level'] in ['high_risk', 'liquidatable']:
        for reason in risk_assessment['reasons']:
            if '🚨' in reason or '⚠️' in reason or '🔴' in reason or '🟡' in reason:
                warnings.append(reason)
    
    # 发送告警（仅在有实际风险时）
    if warnings and ENABLE_TELEGRAM:
        send_alert(metrics, warnings)
    
    # 每日报告（北京时间早上9点）
    if ENABLE_TELEGRAM:
        beijing_now = get_beijing_time()
        current_date = beijing_now.date()
        current_hour = beijing_now.hour
        
        if current_hour == 9 and last_daily_report_date != current_date:
            logger.info(f"北京时间 {beijing_now.strftime('%Y-%m-%d %H:%M:%S')}，发送每日报告")
            send_daily_report(metrics)
            last_daily_report_date = current_date
    
    # 更新上一次的数据
    previous_metrics = metrics.copy()
    
    return metrics

def main():
    """主函数"""
    logger.info("=" * 60)
    logger.info("OHM Cooler Loans 监控脚本启动")
    logger.info("=" * 60)
    logger.info(f"合约地址: {COOLER_CONTRACT}")
    logger.info(f"账户地址: {ACCOUNT_ADDRESS}")
    logger.info(f"监控间隔: {INTERVAL_SECONDS}秒 ({INTERVAL_SECONDS // 60}分钟)")
    logger.info(f"Telegram 通知: {'启用' if ENABLE_TELEGRAM else '禁用'}")
    logger.info("=" * 60)
    
    # 初始化 Web3
    try:
        w3 = init_web3()
    except Exception as e:
        logger.error(f"初始化 Web3 失败: {e}")
        sys.exit(1)
    
    # 发送启动通知（包含完整监控数据）
    if ENABLE_TELEGRAM:
        try:
            logger.info("正在获取初始监控数据...")
            # 先执行一次监控获取数据
            metrics = monitor_once(w3)
            # 发送包含完整数据的启动通知
            message = generate_status_message('startup', metrics=metrics, chain="Ethereum" if CHAIN_ID == 1 else f"Chain {CHAIN_ID}")
            send_telegram_message(message)
            logger.info("启动通知已发送")
        except Exception as e:
            logger.warning(f"发送启动通知失败: {e}")
    
    # 主循环
    iteration = 1  # 从1开始，因为已经执行了一次监控
    while True:
        iteration += 1
        logger.info(f"开始第 {iteration} 次监控...")
        
        try:
            monitor_once(w3)
            logger.info(f"监控成功，等待 {INTERVAL_SECONDS} 秒...")
            
        except KeyboardInterrupt:
            logger.info("收到中断信号，停止监控")
            break
        
        except Exception as e:
            logger.error(f"监控失败: {e}", exc_info=True)
            
            if ENABLE_TELEGRAM:
                beijing_now = get_beijing_time()
                error_msg = f"""❌ <b>监控错误</b>

⏰ {beijing_now.strftime('%Y-%m-%d %H:%M:%S')} (北京时间)
OHM Cooler Loans
📍 账户: <code>{ACCOUNT_ADDRESS[:8]}...</code>

错误信息: {str(e)}

将在 {INTERVAL_SECONDS} 秒后重试..."""
                send_telegram_message(error_msg)
        
        # 等待下一次监控
        try:
            time.sleep(INTERVAL_SECONDS)
        except KeyboardInterrupt:
            logger.info("收到中断信号，停止监控")
            break
    
    logger.info("监控已停止")

if __name__ == '__main__':
    main()

