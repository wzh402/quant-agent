"""
视频管理服务 - 统一管理视频数据的获取和存储
"""

import json
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Any
from services.youtube_service import YouTubeService
from core.database import DatabaseManager
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger

logger = setup_logger(__name__)


class VideoManager:
    """视频管理服务，负责视频数据的获取、存储和管理"""

    def __init__(self, youtube_service: YouTubeService, db_manager: DatabaseManager):
        self.youtube_service = youtube_service
        self.db_manager = db_manager

    def get_videos(
        self,
        channel_id: str,
        start_date: datetime,
        end_date: datetime,
        source: str = "api",
        search_mode: str = "date_range",
        max_videos: int = 50,
    ) -> List[Tuple[str, str, datetime]]:
        """
        获取视频列表

        Args:
            channel_id: 频道ID
            start_date: 开始日期
            end_date: 结束日期
            source: 数据源 ('api' 或 'database')
            search_mode: 搜索模式 ('latest' 或 'date_range')
            max_videos: 最大视频数量
        """
        if source == "database":
            return self._get_videos_from_database(channel_id, start_date, end_date)
        else:
            return self._get_videos_from_api(
                channel_id, start_date, end_date, search_mode, max_videos
            )

    def _get_videos_from_database(
        self, channel_id: str, start_date: datetime, end_date: datetime
    ) -> List[Tuple[str, str, datetime]]:
        """从数据库获取视频"""
        logger.info(f"从数据库获取频道 {channel_id} 的视频")
        return self.db_manager.get_videos_from_db(channel_id, start_date, end_date)

    def _get_videos_from_api(
        self,
        channel_id: str,
        start_date: datetime,
        end_date: datetime,
        search_mode: str,
        max_videos: int,
    ) -> List[Tuple[str, str, datetime]]:
        """从API获取视频并存储到数据库"""
        logger.info(f"从API获取频道 {channel_id} 的视频")

        if search_mode == "latest":
            videos = self.youtube_service.get_latest_videos(channel_id, max_videos)
            # 存储视频信息到数据库
            for video_url, video_title, published_at, item in videos:
                self._store_video_to_db(
                    channel_id, video_url, video_title, published_at, item
                )
            return videos

        # 动态循环获取指定时间范围内的所有视频
        all_videos = []
        current_end_date = end_date
        target_start_date = start_date

        while True:
            # 计算当前查询的开始日期（向前30天）
            current_start_date = current_end_date - timedelta(days=30)
            # 确保不超过目标开始日期
            if current_start_date < target_start_date:
                current_start_date = target_start_date

            logger.info(
                f"获取时间范围: {DateUtils.format_datetime(current_start_date)} 到 {DateUtils.format_datetime(current_end_date)}"
            )

            # 调用API获取当前时间范围的视频
            batch_videos = self.youtube_service.get_videos_by_date_range(
                channel_id, current_start_date, current_end_date, max_videos
            )

            logger.info(f"本批次获取到 {len(batch_videos)} 个视频")

            # 存储视频信息到数据库
            for video_url, video_title, published_at, item in batch_videos:
                self._store_video_to_db(
                    channel_id, video_url, video_title, published_at, item
                )

            # 添加到总结果中
            all_videos.extend(batch_videos)

            # 判断是否需要继续循环
            if len(batch_videos) < max_videos:
                # 视频数量小于最大值，说明这个时间范围内的视频已全部获取
                if current_start_date <= target_start_date:
                    # 已达到目标开始日期，结束循环
                    break
                else:
                    # 继续向前查询下一个月
                    current_end_date = current_start_date
            else:
                # 视频数量达到最大值，可能还有更多视频
                if batch_videos:
                    # 获取当前批次最早的视频日期作为下次查询的结束日期
                    earliest_date = min(video[2] for video in batch_videos)
                    current_end_date = earliest_date

                    # 如果最早日期已经达到或超过目标开始日期，结束循环
                    if earliest_date <= target_start_date:
                        break
                else:
                    # 没有视频，结束循环
                    break

        logger.info(f"总共获取到 {len(all_videos)} 个视频")
        return all_videos

    def _store_video_to_db(
        self,
        channel_id: str,
        video_url: str,
        video_title: str,
        published_at: datetime,
        item: Dict[str, Any],
    ):
        """存储视频信息到数据库"""
        video_item = item

        video_data = {
            "video_url": video_url,
            "channel_id": channel_id,
            "video_title": video_title,
            "video_date": DateUtils.format_datetime(published_at),
            "item": json.dumps(video_item, ensure_ascii=False),
        }

        self.db_manager.insert_video(video_data)
        logger.info(f"视频已存储到数据库: {video_title}")

    def ensure_channel_id(self, channel_symbol: str) -> str:
        """确保获取到频道ID"""
        # 首先从数据库查找
        channel_id = self.db_manager.get_channel_id_by_symbol(channel_symbol)

        if not channel_id:
            # 如果数据库中没有，从API获取
            logger.warning(f"数据库中未找到频道 {channel_symbol}，尝试从API获取")
            channel_id = self.youtube_service.find_channel_id(channel_symbol)

            if channel_id:
                # TODO: 这里可以添加将频道信息存储到数据库的逻辑
                logger.info(f"从API获取到频道ID: {channel_id}")
            else:
                logger.error(f"无法获取频道 {channel_symbol} 的ID")

        return channel_id
