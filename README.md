# Quant-Agent 美股分析系统 📈

一个基于 AI 的 YouTube 视频分析系统，专门用于分析美股投资相关的 YouTube 视频内容，提取投资观点和股票预测。

## ✨ 项目特点

- 🤖 **AI 驱动**: 使用 Google Gemini 进行智能视频内容分析
- 📊 **专业分析**: 专门针对美股投资内容进行深度分析
- 🔄 **自动化**: 支持每日自动分析和历史数据回测
- 📈 **多维度**: 提取新闻事件、投资观点、股票预测和影响时间范围
- 🎯 **聚合分析**: Master Analyzer 聚合多个博主观点，生成综合评分
- 📋 **灵活查询**: 支持按日期、股票代码查询和导出分析结果

## 🏗️ 项目架构

```
quant-agent/
├── config/                 # 配置管理
│   ├── __init__.py
│   └── config.py           # 统一配置类
├── core/                   # 核心业务逻辑
│   ├── __init__.py
│   ├── database.py         # 数据库管理
│   ├── gemini_client.py    # Gemini AI 客户端
│   ├── master_analyzer.py  # 主分析器（观点聚合）
│   ├── results_query.py    # 结果查询和导出
│   └── youtube_pipeline.py # 核心数据管道
├── services/               # 外部服务接口
│   ├── __init__.py
│   ├── video_manager.py    # 视频管理服务
│   └── youtube_service.py  # YouTube API 服务
├── utils/                  # 工具函数
│   ├── __init__.py
│   ├── date_utils.py       # 日期时间工具
│   └── logger_config.py    # 日志配置
├── scripts/                # 可执行脚本
│   ├── __init__.py
│   ├── daily_pipeline.py   # 每日自动分析
│   ├── historical_analysis.py # 历史数据分析
│   └── query_results.py    # 查询分析结果
├── db/                     # 数据库文件
├── log/                    # 日志文件
├── results/                # 导出结果
├── requirements.txt        # 依赖包
└── README.md              # 项目文档
```

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <your-repo-url>
cd youtube-agent2

# 安装依赖
pip install -r requirements.txt
```

### 2. 环境变量配置

创建 `.env` 文件并设置必要的环境变量：

```bash
# Google API 配置
GOOGLE_API_KEY=your_youtube_api_key_here

# Gemini AI 配置（可选，使用默认模型）
GEMINI_MODEL=gemini-2.0-flash-exp
```

**获取 API Key：**
- YouTube API Key: 访问 [Google Cloud Console](https://console.cloud.google.com/)，启用 YouTube Data API v3
- Gemini API: 使用 Google 的 Gemini 服务（通常包含在 Google Cloud 中）

### 3. 初始化系统

```bash
# 测试系统功能
python test_system.py

# 初始化数据库和基本配置
python -c "from config import Config; from core import DatabaseManager; db = DatabaseManager(); db.init_tables(); print('数据库初始化完成')"
```

## 📱 使用方法

### 每日自动分析

```bash
# 运行每日分析（分析昨日到今日的视频）
python scripts/daily_pipeline.py

# 运行每日分析并生成 Master Analysis
python scripts/daily_pipeline.py --master-analysis

# 指定特定日期
python scripts/daily_pipeline.py --date 2025-06-05
```

### 历史数据分析

```bash
# 分析指定日期范围
python scripts/historical_analysis.py --start-date 2025-06-01 --end-date 2025-06-05

# 分析特定频道
python scripts/historical_analysis.py --start-date 2025-06-01 --end-date 2025-06-05 --channels "@NaNaShuoMeiGu,@SUNNYFINANCE"

# 运行 Master Analysis
python scripts/historical_analysis.py --start-date 2025-06-01 --end-date 2025-06-05 --master-analysis
```

### 查询分析结果

```bash
# 查询今日所有结果
python scripts/query_results.py

# 查询指定日期
python scripts/query_results.py --date 2025-06-05

# 查询特定股票
python scripts/query_results.py --stock AAPL

# 查询并导出（不显示详情）
python scripts/query_results.py --date 2025-06-05 --export-only
```

## 🔧 核心功能

### 1. 视频内容分析

系统使用 Google Gemini AI 分析 YouTube 视频，提取：

- **新闻事件**: 客观的市场新闻和事件
- **博主观点**: 针对事件的主观分析和看法
- **股票预测**: 对特定股票的趋势预测（超级看涨/看涨/中立/看跌/超级看跌）
- **影响时间**: 预测影响的时间范围（1-3天/一周/一个月及以上）

### 2. Master Analysis 聚合分析

- 收集多个博主对同一股票的观点
- 使用 AI 算法计算综合评分（-1 到 +1）
- 生成股票的整体趋势预测
- 提供详细的观点摘要和分歧分析

### 3. 数据管理

- **SQLite 数据库**: 存储所有分析结果
- **自动去重**: 避免重复分析同一视频
- **时区统一**: 统一使用美东时间（EST/EDT）
- **数据导出**: 支持 TXT 格式导出分析报告

## 📊 数据库结构

### analysis_result 表
存储基础视频分析结果：
- 视频 URL 和基本信息
- 新闻事件和日期
- 博主观点和股票预测
- 影响时间范围

### master_result 表
存储聚合分析结果：
- 股票代码和分析日期
- 综合评分和博主评分详情
- 聚合观点摘要
- 创建时间

### channel_management 表
管理 YouTube 频道信息：
- 频道名称和标识符
- 频道 ID 缓存

### video_management 表
管理视频处理状态：
- 视频 URL 和标题
- 处理状态和时间戳

## ⚙️ 配置选项

### 频道配置

在 `config/config.py` 中配置要分析的 YouTube 频道：

```python
channel_list: List[str] = field(default_factory=lambda: [
    "@NaNaShuoMeiGu",      # NaNa说美股
    "@SUNNYFINANCE",       # 阳光财经
    "@RhinoFinance",       # 视野环球财经
    "@美股研究社",           # 美股研究社
    # 添加更多频道...
])
```

### 分析参数

- `max_videos_per_channel`: 每个频道最大视频数量
- `max_videos_to_check`: API 检查的最大视频数
- `video_source`: 视频来源（'upload' 或 'search'）
- `search_mode`: 搜索模式（'latest' 或 'date_range'）

## 🔍 进阶用法

### 自定义时间范围

```python
from config import Config
from core import YouTubePipeline

config = Config()
config.custom_start_date = "2025-06-01"
config.custom_end_date = "2025-06-05"

pipeline = YouTubePipeline(config)
pipeline.run(mode='custom')
```

### 程序化查询

```python
from core import ResultsQuery

query = ResultsQuery()
results = query.query_results(stock_symbol="AAPL", daily_date="2025-06-05")
query.export_to_file("2025-06-05", "AAPL")
```

### 批量 Master Analysis

```python
from core import MasterAnalyzer
from config import Config

config = Config()
analyzer = MasterAnalyzer(config)
analyzer.run_analysis(["AAPL", "MSFT", "GOOGL"], "2025-06-05")
```

## 📝 输出示例

### 基础分析结果

```
📊 股票: AAPL | 日期: 2025-06-05
总体评分: 📈 0.650 (看涨)

博主评分详情:
  • NaNa说美股: 📈 0.700 (看涨)
  • 阳光财经: 📈 0.600 (看涨)

博主观点摘要:
  📝 NaNa说美股: 📈 0.700 (看涨)
    新闻事件: 苹果发布新款Vision Pro头显
    观点总结: 认为新产品将推动公司营收增长
    影响时间: 未来一个月及以上
```

### Master Analysis 汇总

```
📊 总分汇总表格
============================================================
股票    │ 日期         │ 总分          
──────┼────────────┼─────────────
AAPL  │ 2025-06-05 │ 📈0.65       
MSFT  │ 2025-06-05 │ 📈0.60       
GOOGL │ 2025-06-05 │ ⚖️-0.13      
```

## 🛠️ 开发和维护

### 运行测试

```bash
# 运行系统测试
python test_system.py

# 检查模块导入
python -c "from config import Config; from core import *; from services import *; print('所有模块导入正常')"
```

### 日志查看

```bash
# 查看今日日志
tail -f log/video_analysis_$(date +%Y%m%d).log

# 查看错误日志
grep ERROR log/video_analysis_*.log
```

### 数据库维护

```bash
# 备份数据库
cp db/youtube_analysis.db db/backup_$(date +%Y%m%d).db

# 查看数据库状态
python -c "from core import DatabaseManager; db = DatabaseManager(); print('数据库连接正常')"
```

## 🤝 贡献指南

1. Fork 本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🆘 故障排除

### 常见问题

1. **API 配额错误**: 检查 Google API 配额限制，考虑添加延迟
2. **Gemini 分析失败**: 确认网络连接和 API 权限
3. **时区问题**: 确保系统时区设置正确，使用美东时区
4. **数据库锁定**: 重启程序或检查并发访问

### 获取帮助

- 查看日志文件了解详细错误信息
- 运行 `python test_system.py` 诊断系统状态
- 检查环境变量配置是否正确

## 📞 联系信息

如有问题或建议，请通过以下方式联系：

- 项目 Issues: [GitHub Issues](your-repo-issues-url)
- 邮箱: your-email@example.com

---

**注意**: 本系统仅供学习和研究使用，投资有风险，请谨慎决策。
