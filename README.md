# A股量化交易系统

一个用于学习和模拟交易的A股量化交易系统，集成数据获取、策略回测、风险管理、实盘交易等功能。

## 项目简介

本项目是一个完整的量化交易系统框架，旨在帮助开发者学习和实践量化交易策略。系统基于 Backtrader 框架构建，提供丰富的数据处理能力和策略开发工具。

## 功能特性

- **数据管理**：通过 AkShare 获取 A 股市场数据，支持本地数据库存储
- **股票筛选**：基于多种指标和条件筛选符合条件的股票
- **策略开发**：提供策略模板和常用技术指标库
- **风险控制**：仓位管理、止损止盈、风险监控
- **交易执行**：支持模拟交易和实盘交易（需券商接口）
- **绩效分析**：交易记录分析、收益统计、可视化报表

## 技术架构

### 核心技术栈

- **Backtrader**：量化交易回测框架
- **AkShare**：A股数据获取
- **Streamlit**：Web 界面展示
- **Pandas/NumPy**：数据处理
- **SQLAlchemy**：数据库管理
- **Pydantic**：数据验证
- **Plotly**：交互式图表

### 架构设计

```
┌─────────────────────────────────────────┐
│           Streamlit Web UI              │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│          Trading Engine (Backtrader)     │
├──────────┬──────────┬─────────┬─────────┤
│ Screening│Strategies│  Risk   │Trading  │
└──────────┴──────────┴─────────┴─────────┘
                    ↓
┌─────────────────────────────────────────┐
│         Data Layer (SQLAlchemy)         │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│      External Data (AkShare API)        │
└─────────────────────────────────────────┘
```

## 安装步骤

### 前置要求

- Python 3.9+
- pip 包管理器

### 安装依赖

```bash
# 克隆项目
git clone https://github.com/liujingfeng-123/auto-transaction.git
cd auto-transaction

# 安装依赖
pip install -r requirements.txt

# 验证安装
python -c "import backtrader, akshare, streamlit; print('All packages imported successfully!')"
```

### 运行项目

```bash
# 启动 Web 界面
streamlit run app.py
```

## 目录结构

```
autoPayment/
├── src/                    # 源代码目录
│   ├── data/              # 数据获取和管理
│   ├── screening/         # 股票筛选模块
│   ├── strategies/        # 交易策略
│   ├── risk/              # 风险管理
│   ├── trading/           # 交易执行
│   ├── performance/       # 绩效分析
│   └── utils/             # 工具函数
├── tests/                 # 测试代码
├── config/                # 配置文件
├── data/                  # 数据存储
├── logs/                  # 日志文件
├── requirements.txt       # 依赖列表
├── README.md             # 项目说明
└── .gitignore            # Git 忽略规则
```

## 模块说明

### src/data
数据获取、清洗、存储和管理模块

### src/screening
股票筛选逻辑，支持基本面、技术面等多维度筛选

### src/strategies
交易策略库，包含常用策略模板和自定义策略

### src/risk
风险控制模块，包括仓位管理、止损止盈等

### src/trading
交易执行引擎，支持模拟和实盘交易

### src/performance
绩效分析和可视化模块

### src/utils
通用工具函数和辅助类

## 开发指南

### 代码风格

- 遵循 PEP 8 编码规范
- 使用类型注解（Type Hints）
- 编写单元测试

### 测试

```bash
# 运行所有测试
pytest tests/

# 运行特定测试文件
pytest tests/test_data.py
```

## 许可证

本项目仅供学习和研究使用，不构成任何投资建议。

## 免责声明

量化交易存在风险，历史表现不代表未来收益。使用本系统进行实盘交易需谨慎，开发者不承担任何投资损失责任。