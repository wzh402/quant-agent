"""
配置管理类 - 统一管理所有配置项
"""

import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Tuple
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger
from dotenv import load_dotenv

logger = setup_logger(__name__)


@dataclass
class Config:
    """配置类，统一管理所有配置项"""

    # YouTube API 配置
    youtube_api_service_name: str = "youtube"
    youtube_api_version: str = "v3"

    # 频道列表
    channel_list: List[str] = field(
        default_factory=lambda: [
            "@NaNaShuoMeiGu",
            "@SUNNYFINANCE",
            "@David_analyze_stock",
            "@RhinoFinance",
            "@美股研究社",
            "@TradesMax",
            "@老李玩钱",
            "@MeiTouJun",
            "@MeiTouNews",
            "@GrahamStephan",
            "@bellafinance",
            "@nick_valueinvesting",
            "@parkevtatevosiancfa9544",
            "@StockChartsTV",
            "@claytrader",
            "@investorsbusinessdaily",
            "@StockswithJosh",
            "@MarkRoussinCPA",
            "@AverageJoeInvestor",
        ]
    )

    # 股票列表配置
    stock_symbols: List[str] = field(
        default_factory=lambda: [
            "SPY",
            "QQQ",
            "GOOGL",
            "AAPL",
            "NVDA",
            "META",
            "AMZN",
            "MSFT",
            "TSLA",
        ]
    )

    # Gemini 配置
    gemini_model: str = "gemini-2.5-flash"
    # gemini_model: str = "gemini-2.5-pro"
    max_retries: int = 3

    # 视频获取配置
    max_videos_to_check: int = 10
    max_videos_per_channel: int = 50
    search_mode: str = "latest"  # 'latest' 或 'date_range'

    # 自定义日期范围 (手动模式使用)
    _custom_start_date: Optional[datetime] = DateUtils.parse_date_string(
        "2024-01-01 00:00:00"
    )
    _custom_end_date: Optional[datetime] = DateUtils.parse_date_string(
        "2024-01-02 04:59:59"
    )

    # 视频数据源配置
    video_source: str = "api"  # 'api' 或 'database'

    @property
    def google_api_key(self) -> Optional[str]:
        """获取Google API密钥"""
        load_dotenv()
        return os.environ.get("GOOGLE_API_KEY")

    @property
    def feishu_webhook_url(self) -> Optional[str]:
        """获取飞书机器人Webhook URL"""
        load_dotenv()
        return os.environ.get("FEISHU_WEBHOOK_URL")

    @property
    def feishu_app_id(self) -> Optional[str]:
        """获取飞书企业应用 App ID"""
        load_dotenv()
        return os.environ.get("FEISHU_APP_ID")

    @property
    def feishu_app_secret(self) -> Optional[str]:
        """获取飞书企业应用 App Secret"""
        load_dotenv()
        return os.environ.get("FEISHU_APP_SECRET")

    @property
    def feishu_receive_id(self) -> Optional[str]:
        """获取飞书接收消息的用户ID"""
        load_dotenv()
        return os.environ.get("FEISHU_RECEIVE_ID")

    def get_date_range(self, mode: str = "daily") -> Tuple[datetime, datetime]:
        """
        获取日期范围

        Args:
            mode: 'daily' 表示每日自动模式, 'custom' 表示手动指定模式
        """
        if mode == "daily":
            return DateUtils.get_daily_date_range()
        elif mode == "custom" and self._custom_start_date and self._custom_end_date:
            return self._custom_start_date, self._custom_end_date
        else:
            raise ValueError("Invalid mode or missing custom date range")

    def set_custom_date_range(self, start_date: str, end_date: str):
        """
        设置自定义日期范围

        Args:
            start_date: 开始日期字符串，格式：YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DD
            end_date: 结束日期字符串，格式：YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DD
        """
        try:
            self._custom_start_date = DateUtils.parse_date_string(start_date)
            self._custom_end_date = DateUtils.parse_date_string(end_date)
            logger.info(f"设置自定义日期范围: {start_date} 到 {end_date}")
        except ValueError as e:
            logger.error(f"日期格式错误: {e}")
            raise

    def validate(self) -> bool:
        """验证配置"""
        if not self.google_api_key:
            logger.error("请设置 GOOGLE_API_KEY 环境变量")
            return False

        if self.search_mode not in ["latest", "date_range"]:
            logger.error("搜索模式必须是 'latest' 或 'date_range'")
            return False

        if not self.channel_list:
            logger.error("频道列表不能为空")
            return False

        if self.video_source not in ["api", "database"]:
            logger.error("视频数据源必须是 'api' 或 'database'")
            return False

        return True
