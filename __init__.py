"""
美股信息分析Agent
"""

__version__ = "1.0.0"
__author__ = "wzh"
__description__ = "Quantitative trading agent for US stock market analysis and prediction based on current market information"

# 主要模块导入
from .config import Config
from .core import (
    DatabaseManager,
    GeminiClient,
    YouTubePipeline,
    MasterAnalyzer,
    ResultsQuery,
)
from .services import YouTubeService, VideoManager
from .utils import DateUtils, setup_logger

__all__ = [
    "Config",
    "DatabaseManager",
    "GeminiClient",
    "YouTubePipeline",
    "MasterAnalyzer",
    "ResultsQuery",
    "YouTubeService",
    "VideoManager",
    "DateUtils",
    "setup_logger",
]
