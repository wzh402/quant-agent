"""
YouTube数据管道 - 核心业务逻辑类
"""

import time
from datetime import datetime
from typing import List, Tuple
from config.config import Config
from core.database import DatabaseManager
from core.gemini_client import GeminiClient
from services.youtube_service import YouTubeService
from services.video_manager import VideoManager
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger

logger = setup_logger(__name__)


class YouTubePipeline:
    """YouTube数据管道，负责完整的视频分析流程"""

    def __init__(self, config: Config):
        self.config = config
        self.db_manager = DatabaseManager()
        self.youtube_service = None
        self.gemini_client = None
        self.video_manager = None

    def initialize(self) -> bool:
        """初始化所有服务"""
        try:
            # 初始化数据库
            self.db_manager.init_tables()

            # 初始化YouTube服务
            self.youtube_service = YouTubeService(self.config.google_api_key)
            if not self.youtube_service.service:
                return False

            # 初始化Gemini客户端
            self.gemini_client = GeminiClient(self.config.gemini_model)
            if not self.gemini_client.client:
                return False

            # 初始化视频管理器
            self.video_manager = VideoManager(self.youtube_service, self.db_manager)

            logger.info("YouTube Pipeline 初始化成功")
            return True

        except Exception as e:
            logger.error(f"YouTube Pipeline 初始化失败: {e}")
            return False

    def run(self, mode: str = "daily") -> bool:
        """
        运行完整的分析流程

        Args:
            mode: 'daily' 表示每日自动模式, 'custom' 表示手动指定模式
        """
        try:
            if not self.initialize():
                return False

            # 获取日期范围
            start_date, end_date = self.config.get_date_range(mode)
            logger.info(
                f"开始分析时间范围: {DateUtils.format_datetime(start_date)} 到 {DateUtils.format_datetime(end_date)}"
            )

            # 处理每个频道
            success_count = 0
            total_channels = len(self.config.channel_list)

            for channel_symbol in self.config.channel_list:
                logger.info(
                    f"处理频道: {channel_symbol} ({success_count + 1}/{total_channels})"
                )

                if self._process_channel(channel_symbol, start_date, end_date):
                    success_count += 1

                # 添加延迟避免API限制
                time.sleep(1)

            logger.info(
                f"管道运行完成！成功处理 {success_count}/{total_channels} 个频道"
            )
            return success_count > 0

        except Exception as e:
            logger.error(f"管道运行失败: {e}")
            return False

    def _process_channel(
        self, channel_symbol: str, start_date: datetime, end_date: datetime
    ) -> bool:
        """处理单个频道"""
        try:
            # 获取频道ID
            channel_id = self.video_manager.ensure_channel_id(channel_symbol)
            if not channel_id:
                logger.error(f"无法获取频道 {channel_symbol} 的ID")
                return False

            # 获取视频列表
            videos = self.video_manager.get_videos(
                channel_id=channel_id,
                start_date=start_date,
                end_date=end_date,
                source=self.config.video_source,
                search_mode=self.config.search_mode,
                max_videos=self.config.max_videos_per_channel,
            )

            if not videos:
                logger.warning(f"频道 {channel_symbol} 没有找到符合条件的视频")
                return True  # 没有视频不算失败

            logger.info(f"频道 {channel_symbol} 找到 {len(videos)} 个视频")

            # 分析每个视频
            analyzed_count = 0
            for video_url, video_title, published_at, item in videos:
                if self._process_video(
                    video_url, video_title, channel_symbol, published_at
                ):
                    analyzed_count += 1

                # 添加延迟避免API限制
                # time.sleep(60)

            logger.info(
                f"频道 {channel_symbol} 成功分析 {analyzed_count}/{len(videos)} 个视频"
            )
            return analyzed_count > 0

        except Exception as e:
            logger.error(f"处理频道 {channel_symbol} 时发生错误: {e}")
            return False

    def _process_video(
        self,
        video_url: str,
        video_title: str,
        channel_symbol: str,
        published_at: datetime,
    ) -> bool:
        """处理单个视频"""
        try:
            # 检查视频是否已分析
            if self.db_manager.is_video_analyzed(video_url):
                logger.info(f"视频 {video_title} 已分析过，跳过")
                return True

            # 使用Gemini分析视频（带重试解析）
            published_at_str = DateUtils.format_datetime(published_at)
            results = self.gemini_client.analyze_video_with_retry_parsing(
                video_url, video_title, channel_symbol, published_at_str
            )
            if results:
                self._save_to_db(results)
                logger.info(f"视频 {video_title} 分析完成，共 {len(results)} 条结果")
                time.sleep(30)  # 添加延迟避免API限制
                return True
            else:
                logger.warning(f"视频 {video_title} 没有有效的分析结果")
                return False

        except Exception as e:
            logger.error(f"处理视频 {video_title} 时发生错误: {e}")
            return False

    def _save_to_db(self, results: List[dict]):
        """保存分析结果到数据库"""
        try:
            self.db_manager.insert_analysis_results(results)
        except Exception as e:
            logger.error(f"保存分析结果到数据库时发生错误: {e}")
            raise


if __name__ == "__main__":
    config = Config()
    pipeline = YouTubePipeline(config)

    if pipeline.run(mode="daily"):
        logger.info("YouTube数据管道运行成功")
    else:
        logger.error("YouTube数据管道运行失败")
