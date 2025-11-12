# OHM Cooler Loans 监控脚本

监控以太坊上 OHM Cooler Loans 合约的账户仓位，提供实时监控、数据记录和 Telegram 通知。

## ✨ 功能

- **🎯 风险距离监控**: 重点监控 Risk Ratio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount（核心清算风险指标）
- **💡 智能操作建议**: 当风险升高时，自动计算需要还债的具体金额
- **实时监控**: 抵押品、价格、债务、清算阈值、健康因子等核心指标
- **利息计算**: 自动计算每日、每周、每月应付利息（基于 0.5% APR）
- **风险评估**: 智能评估仓位风险等级（🟢安全 / 🟡关注 / 🔴高风险 / ⚠️可清算）
- **清算预警**: 基于官方风控逻辑，精准预警清算风险
- **数据持久化**: 自动保存日志和 CSV 数据
- **智能告警**: 风险距离 < 3% 触发高风险警告，<= 0% 触发紧急清算警告
- **Telegram 通知**: 每日报告、风险告警、操作建议、错误通知（可选）
- **高频监控**: 建议 5-10 分钟轮询一次，实时掌握风险状态

## 🚀 快速开始
### 1. 创建虚拟环境（推荐）

```bash
# 安装 virtualenv
pip install virtualenv
# 创建虚拟环境
python3 -m virtualenv .venv

# 激活虚拟环境
source .venv/bin/activate

# 验证虚拟环境
python --version
which python
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

**依赖说明**:
- `web3`: 与以太坊区块链交互
- `requests`: 获取 gOHM 价格
- `python-telegram-bot`: Telegram 通知（可选）

### 3. 配置

编辑 `config.py` 文件：

```python
# 合约和账户配置
COOLER_CONTRACT = '0xdb591Ea2e5Db886dA872654D58f6cc584b68e7cC'
ACCOUNT_ADDRESS = '0x5FFa3e08CC2424B8C9955f8757B0A6d6499A60D9'  # 修改为你的地址

# RPC 节点（建议使用付费节点以获得更好的稳定性）
RPC_URL = 'https://eth.llamarpc.com'
# RPC_URL = 'https://mainnet.infura.io/v3/YOUR_PROJECT_ID'

# 监控间隔（秒）
# 建议：5-10 分钟，实时监控清算风险
INTERVAL_SECONDS = 300  # 5分钟

# Telegram 配置（可选）
ENABLE_TELEGRAM = False  # 改为 True 启用
TELEGRAM_BOT_TOKEN = ''  # 你的 Bot Token
TELEGRAM_CHAT_IDS = []   # 你的 Chat ID 列表

# 风险阈值配置（专注核心指标）
# 详见配置文件中的 RISK_RATIO 和 HEALTH_FACTOR 相关参数
```

**获取 Telegram Bot Token**:
1. 在 Telegram 搜索 `@BotFather`
2. 发送 `/newbot` 创建新 Bot
3. 按提示完成创建，获得 Token
4. 给你的 Bot 发送一条消息
5. 访问 `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` 获取 Chat ID

### 4. 运行

```bash
# 启动监控
./start.sh

# 查看状态
./status.sh

# 停止监控
./stop.sh
```

**脚本说明：**
- `start.sh` - 启动监控
- `status.sh` - 查看监控状态、进程信息和最近日志
- `stop.sh` - 优雅地停止监控进程

**查看实时日志：**
```bash
tail -f logs/monitor_$(date +%Y%m%d).log
```

## 📊 监控指标

| 指标 | 说明 | 来源 |
|------|------|------|
| Collateral | 抵押品数量 (gOHM) | accountPosition() |
| Collateral Value | 抵押品价值 (USD) | 数量 × gOHM 价格 |
| gOHM Price | gOHM 当前价格 | CoinGecko API |
| **Current Debt** | **当前债务 (USDS)（关键）** | accountPosition() |
| **Liquidation Debt** | **清算阈值 (USDS)（关键）** | accountPosition() |
| Max Origination Debt | 最大可借金额 (USDS) | accountPosition() |
| **Risk Ratio** | **风险距离（最关键）** | (liquidationDebt - currentDebt) / liquidationDebt |
| **Health Factor** | **健康因子（关键）** | accountPosition() |

**🎯 风险比率说明（最关键的清算指标）**:

```
riskRatio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount
```

| 条件 | 风险等级 | 说明 |
|------|----------|------|
| `riskRatio > 0.05` | 🟢 安全 | 距离清算线 >5%，非常安全 |
| `0.03 < riskRatio ≤ 0.05` | 🟡 关注 | 距离清算线 3-5%，风险上升 |
| `0 < riskRatio ≤ 0.03` | 🔴 高风险 | 距离清算线 <3%，**即将触发清算** |
| `riskRatio ≤ 0` 或 `healthFactor ≤ 1` | ⚠️ 可清算状态 | **满足清算条件** |

**示例（当前账户）**:
- `currentDebt ≈ 50,217.70 USDS`
- `liquidationDebtAmount ≈ 55,813.62 USDS`
- `healthFactor ≈ 1.1114`
- `riskRatio = (55,813.62 - 50,217.70) / 55,813.62 ≈ 0.10 (10%)`
- → 当前风险距离约 **10%**，**处于安全状态（🟢）**

**如何避免清算：**
- 📍 **还债降低风险**: 还一部分债 → 降低 currentDebt → 增加风险距离
- 📍 **或增加抵押**: 加更多 gOHM 抵押 → 提高 collateral → 增加 liquidationDebtAmount

**违约机制** (根据[官方文档](https://docs.olympusdao.finance/main/overview/cooler-loans)):
- ❌ **无价格清算**: Cooler Loans 不会因为 gOHM 价格下跌而清算
- ⚠️ **唯一风险**: 当未支付利息超过治理定义的阈值时才会违约
- 💰 **固定利率**: 0.5% 年化利率，持续计息
- 🔄 **随时还款**: 无惩罚，可部分或全额还款

## 📁 输出文件

```
logs/monitor_YYYYMMDD.log            # 每日日志
data/cooler_loans_YYYYMMDD.csv       # 每日数据
```

**CSV 字段**:
- `timestamp`: 时间戳
- `account`: 账户地址
- `collateral`: 抵押品数量 (gOHM)
- `collateral_value`: 抵押品价值 (USD)
- `current_debt`: 当前债务 (USDS)
- `current_ltv`: 当前 LTV
- `liquidation_ltv`: 清算 LTV（关键）
- `ltv_ratio`: LTV 比率 (currentLtv/liquidationLtv)（最关键）
- `health_factor`: 健康因子
- `max_origination_debt`: 最大可借金额 (USDS)
- `liquidation_debt`: 清算债务金额 (USDS)
- `gohm_price`: gOHM 价格 (USD)
- `daily_interest`: 每日应付利息 (USDS)
- `monthly_interest`: 每月应付利息 (USDS)
- `risk_level`: 风险等级 (safe/attention/high_risk/liquidatable)

## 📈 示例输出

```
===========================================================================
监控时间: 2025-11-10 12:00:00
账户地址: 0x5FFa3e08CC2424B8C9955f8757B0A6d6499A60D9
===========================================================================

🔐 抵押品信息:
  └─ 数量: 125.4567 gOHM
  └─ 价格: $3,000.00 / gOHM
  └─ 价值: $376,370.10

💰 债务信息:
  └─ 当前债务: $50,217.70 USDS
  └─ 最大可借: $85,000.00 USDS
  └─ 清算债务: $55,813.62 USDS

🎯 风控核心指标:
  └─ 当前债务: $50,217.70 USDS
  └─ 清算阈值: $55,813.62 USDS
  └─ 健康因子: 1.1114
  └─ 风险距离: 10.03% 🟢 安全

💵 利息估算 (0.5% APR):
  └─ 每日利息: $0.6878 USDS
  └─ 每周利息: $4.8146 USDS
  └─ 每月利息: $20.63 USDS

📊 风险评估:
  └─ 风险等级: 🟢 安全

  详情:
    🟢 安全：距离清算线 10.03%
       健康因子: 1.1114
    ℹ️ 每日利息 $0.6878，月利息 $20.63

===========================================================================
```

## 🔔 Telegram 通知

### 通知规则

1. **启动通知**: 脚本启动时发送一次
2. **每日报告**: 每天早上 09:00（北京时间）自动发送
3. **告警通知**: 仅在以下情况发送
   - 🔴 风险距离 <= 3%（高风险，即将清算）
   - ⚠️ 风险距离 <= 0% 或健康因子 <= 1.0（可清算状态）
   - 🟡 风险距离 3-5%（需要关注）
   - ⚠️ 健康因子 <= 1.05（高风险预警）
   - 📊 显著变化（超过阈值，默认 5%）
   - ❌ 监控错误或异常

### 消息示例

**1. 启动通知**:
```
🚀 监控已启动

⏰ 2025-11-10 10:30:00
📍 账户: 0x5FFa3e...
🔗 链: Ethereum
⏱️ 监控间隔: 60 分钟

风控阈值:
• 🟢 安全: 风险距离 > 5%
• 🟡 关注: 风险距离 3-5%
• 🔴 高风险: 风险距离 < 3%
• ⚠️ 可清算: 风险距离 ≤ 0% 或健康因子 ≤ 1.0

监控已启动，将每日 09:00（北京时间）发送报告
```

**2. 每日报告**（格式与告警相同，无告警原因）:
```
📊 每日监控报告

⏰ 2025-11-10 09:00:00
📍 账户: 0x5FFa3e...

💎 抵押品:
• 数量: 18.5709 gOHM
• 价值: $55,712.70
• 价格: $3,000.00 / gOHM

💰 债务:
• 当前债务: $50,217.70 USDS
• 清算阈值: $55,813.62 USDS
• 最大可借: $55,261.01 USDS

🎯 风险指标:
• 风险距离: 10.03% 🟢
• 健康因子: 1.1114
• 风险等级: 🟢 安全

💵 利息估算 (0.5% APR):
• 每日: $0.6878 USDS
• 月度: $20.63 USDS
```

**3. 风险告警**（同样格式，增加告警原因和操作建议）:
```
🔴 风险告警

⏰ 2025-11-10 12:30:00
📍 账户: 0x5FFa3e...

⚠️ 告警原因:
• 🔴 高风险！距离清算线 2.45%
• 即将触发清算，请立即处理！

💎 抵押品:
• 数量: 18.5709 gOHM
• 价值: $55,712.70
• 价格: $3,000.00 / gOHM

💰 债务:
• 当前债务: $54,500.00 USDS
• 清算阈值: $55,813.62 USDS
• 最大可借: $55,261.01 USDS

🎯 风险指标:
• 风险距离: 2.45% 🔴
• 健康因子: 1.0241
• 风险等级: 🔴 高风险

💵 利息估算 (0.5% APR):
• 每日: $0.7465 USDS
• 月度: $22.40 USDS

💡 操作建议:
• 高风险！距离清算仅 2.45%
• 建议还债 $1,860.78 USDS 至安全水平
```

## ⚙️ 配置说明

### 合约配置

- `COOLER_CONTRACT`: Cooler Loans 合约地址
- `ACCOUNT_ADDRESS`: 要监控的账户地址
- `CHAIN_ID`: 链 ID（1 = Ethereum 主网）
- `RPC_URL`: 以太坊 RPC 节点 URL

### 监控配置

- `INTERVAL_SECONDS`: 监控间隔（秒）

### Telegram 配置

- `ENABLE_TELEGRAM`: 是否启用 Telegram 通知
- `TELEGRAM_BOT_TOKEN`: Telegram Bot Token
- `TELEGRAM_CHAT_IDS`: Chat ID 列表（支持多个接收者）

### Cooler Loans 协议参数

- `ANNUAL_INTEREST_RATE`: 年化利率（0.005 = 0.5%，来自官方文档）
- `MIN_DEBT_AMOUNT`: 最小债务金额（1000 USDS）

### 风险比率阈值（清算风控核心配置）

**计算公式**: `riskRatio = (liquidationDebtAmount - currentDebt) / liquidationDebtAmount`

- `RISK_RATIO_SAFE`: 安全阈值（0.05 = 5%），风险距离 > 5% 为安全
- `RISK_RATIO_WARNING`: 关注阈值（0.03 = 3%），风险距离 3-5% 需要关注
- `RISK_RATIO_CRITICAL`: 临界阈值（0.00 = 0%），风险距离 < 3% 为高风险，<= 0% 为可清算

### 健康因子阈值

- `HEALTH_FACTOR_CRITICAL`: 临界值（1.0），<= 1.0 为可清算状态
- `HEALTH_FACTOR_WARNING`: 预警值（1.05），<= 1.05 为高风险预警

**说明**: 风险比率是最重要的清算风险指标！当风险距离 <= 3% 时立即告警。

## 💡 使用建议

### RPC 节点选择

免费 RPC 节点可能有速率限制和稳定性问题，建议使用：
- [Infura](https://infura.io/)
- [Alchemy](https://www.alchemy.com/)
- [QuickNode](https://www.quicknode.com/)

### 快速命令

```bash
# 启动监控
./start.sh

# 查看运行状态
./status.sh

# 停止监控
./stop.sh

# 查看实时日志
tail -f logs/monitor_$(date +%Y%m%d).log

# 查看最新数据
tail data/*.csv
```

### 后台运行

脚本已支持后台运行。如需使用 `screen` 或 `tmux`：

```bash
# 使用 screen
screen -S ohm-monitor
./start.sh
# Ctrl+A+D 分离，screen -r ohm-monitor 重连

# 使用 tmux
tmux new -s ohm-monitor
./start.sh
# Ctrl+B+D 分离，tmux attach -t ohm-monitor 重连
```

### 监控间隔建议

根据 Cooler Loans 风控要求，建议：
- **推荐配置**: 300-600 秒（5-10 分钟）⭐
- **最小间隔**: 60 秒（1 分钟）
- **日常监控**: 1800 秒（30 分钟）

**说明**: 由于清算风险实时变化，建议使用 5-10 分钟间隔以便及时发现风险。

### 数据备份

定期备份 `data/` 目录：

```bash
# 压缩备份
tar -czf backup_$(date +%Y%m%d).tar.gz data/

# 同步到远程服务器
rsync -avz data/ user@remote:/path/to/backup/
```

## 📝 技术栈

- **Python 3.7+**
- **web3.py**: 以太坊区块链交互
- **requests**: HTTP 请求（获取价格）
- **python-telegram-bot**: Telegram 通知
- **CoinGecko API**: gOHM 价格数据

## 🔧 合约说明

### Cooler Loans 合约

**地址**: `0xdb591Ea2e5Db886dA872654D58f6cc584b68e7cC`

**accountPosition 方法**:
```solidity
function accountPosition(address account) external view returns (
    uint256 collateral,  // 抵押品数量 (18 decimals)
    uint256 debt         // 债务金额 (18 decimals)
)
```

## ⚠️ 注意事项

- 需要稳定的网络连接和可靠的 RPC 节点
- gOHM 价格从 CoinGecko 获取，可能有延迟
- 日志和数据文件按日期自动创建
- Telegram 功能完全可选，不影响核心监控
- 建议定期检查日志和数据文件

## 🐛 故障排除

### 连接失败

```
错误: 无法连接到以太坊节点
```

**解决方案**:
1. 检查网络连接
2. 更换 RPC 节点 URL
3. 确认 RPC 节点服务正常

### 合约调用失败

```
错误: 合约调用失败
```

**解决方案**:
1. 确认合约地址正确
2. 确认账户地址有效
3. 检查 RPC 节点是否支持该方法

### Telegram 通知失败

```
错误: 发送 Telegram 消息失败
```

**解决方案**:
1. 确认 Bot Token 正确
2. 确认 Chat ID 正确
3. 检查网络是否能访问 Telegram API
4. 确认已给 Bot 发送过至少一条消息

## 📂 项目结构

```
monitor-ohm/
├── main.py              # 主程序
├── config.py            # 配置文件
├── requirements.txt     # 依赖列表
├── start.sh            # 启动脚本
├── README.md           # 文档
├── .gitignore          # Git 忽略文件
├── logs/               # 日志目录
│   └── monitor_YYYYMMDD.log
└── data/               # 数据目录
    └── cooler_loans_YYYYMMDD.csv
```

## 🔮 未来计划

- [ ] 支持多账户监控
- [ ] Web 仪表板界面
- [ ] 历史数据分析和图表
- [ ] 更多告警规则（如清算风险预警）
- [ ] Telegram Bot 交互命令（/status, /stats）
- [ ] 支持其他价格源

## 📜 许可证

MIT License

---

**版本**: v1.0.0 | **更新**: 2025-11-10

如有问题或建议，欢迎提交 Issue 或 Pull Request！

