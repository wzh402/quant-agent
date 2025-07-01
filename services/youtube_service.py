"""
YouTube服务类 - 管理YouTube API调用
"""

from datetime import datetime, timedelta
from typing import Optional, List, Tuple, Dict, Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import pytz

from utils.date_utils import DateUtils
from utils.logger_config import setup_logger
from utils.retry_utils import retry_on_failure

logger = setup_logger(__name__)


class YouTubeService:
    """YouTube API服务类"""

    def __init__(
        self, api_key: str, service_name: str = "youtube", version: str = "v3"
    ):
        self.api_key = api_key
        self.service_name = service_name
        self.version = version
        self.service = None
        self._initialize_service()

    def _initialize_service(self) -> bool:
        """初始化YouTube服务"""
        try:
            self.service = build(
                self.service_name, self.version, developerKey=self.api_key
            )
            logger.info("YouTube服务初始化成功")
            return True
        except Exception as e:
            logger.error(f"YouTube服务初始化失败: {e}")
            return False

    @retry_on_failure(max_retries=3)
    def find_channel_id(self, channel_name: str) -> Optional[str]:
        """根据频道名称搜索频道ID"""
        if not self.service:
            logger.error("YouTube服务未初始化")
            return None

        try:
            search_response = (
                self.service.search()
                .list(q=channel_name, part="snippet", type="channel", maxResults=1)
                .execute()
            )

            if not search_response.get("items"):
                logger.warning(f"未找到频道: {channel_name}")
                return None

            channel_id = search_response["items"][0]["snippet"]["channelId"]
            found_channel_title = search_response["items"][0]["snippet"]["title"]
            logger.info(f"找到频道: {found_channel_title} (ID: {channel_id})")
            return channel_id

        except HttpError as e:
            logger.error(f"搜索频道时发生HTTP错误 {e.resp.status}: {e.content}")
            raise
        except Exception as e:
            logger.error(f"搜索频道时发生错误: {e}")
            raise

    def _is_live_content(self, video_title: str, video_snippet: Dict[str, Any]) -> bool:
        """判断是否为直播内容"""
        live_keywords = ["直播", "live", "回放", "replay"]
        title_lower = video_title.lower()

        # 检查标题
        for keyword in live_keywords:
            if keyword in title_lower:
                return True

        # 检查描述
        description = video_snippet.get("description", "").lower()
        for keyword in live_keywords:
            if keyword in description:
                return True

        return False

    @retry_on_failure(max_retries=3)
    def get_latest_videos(
        self, channel_id: str, max_videos: int = 5
    ) -> List[Tuple[str, str, datetime]]:
        """获取最新上传的视频"""
        logger.info(
            f"从最新接口获取频道 {channel_id} 的最新视频，最大数量: {max_videos}"
        )
        if not self.service or not channel_id:
            logger.error("YouTube服务未初始化或频道ID为空")
            return []

        if not channel_id.startswith("UC"):
            logger.error(f"频道ID格式不正确: {channel_id}")
            return []

        uploads_playlist_id = "UU" + channel_id[2:]
        videos = []

        try:
            playlist_items_response = (
                self.service.playlistItems()
                .list(
                    part="snippet,contentDetails",
                    playlistId=uploads_playlist_id,
                    maxResults=max_videos * 2,  # 获取更多以过滤直播
                )
                .execute()
            )

            if not playlist_items_response.get("items"):
                logger.warning(f"频道 {channel_id} 没有视频")
                return []

            logger.info(f"找到 {len(playlist_items_response['items'])} 个视频")
            for item in playlist_items_response["items"]:
                if len(videos) >= max_videos:
                    break

                video_id = item["contentDetails"]["videoId"]
                video_title = item["snippet"]["title"]
                published_at_utc = datetime.fromisoformat(
                    item["snippet"]["publishedAt"].replace("Z", "+00:00")
                )
                published_at_eastern = DateUtils.to_eastern_timezone(published_at_utc)

                # 过滤超过3天的视频
                if published_at_eastern < (
                    DateUtils.get_current_eastern_time() - timedelta(days=3)
                ):
                    continue

                # 过滤直播内容
                if not self._is_live_content(video_title, item["snippet"]):
                    video_url = f"https://www.youtube.com/watch?v={video_id}"
                    videos.append((video_url, video_title, published_at_eastern, item))
                    logger.info(f"获取视频: {video_title}")

            logger.info(f"过滤后取 {len(videos)} 个最新视频")
            return videos

        except HttpError as e:
            logger.error(f"获取最新视频时发生HTTP错误 {e.resp.status}: {e.content}")
            raise
        except Exception as e:
            logger.error(f"获取最新视频时发生错误: {e}")
            raise

    @retry_on_failure(max_retries=3)
    def get_videos_by_date_range(
        self,
        channel_id: str,
        start_date: datetime,
        end_date: datetime,
        max_videos: int = 50,
    ) -> List[Tuple[str, str, datetime]]:
        """根据日期范围获取视频"""
        logger.info(
            f"从日期范围接口获取频道 {channel_id} 的视频，时间范围: {start_date} 到 {end_date}"
        )
        if not self.service or not channel_id:
            logger.error("YouTube服务未初始化或频道ID为空")
            return []

        if not channel_id.startswith("UC"):
            logger.error(f"频道ID格式不正确: {channel_id}")
            return []

        # 确保日期为美东时区
        start_date = DateUtils.to_eastern_timezone(start_date)
        end_date = DateUtils.to_eastern_timezone(end_date)

        videos = []

        try:
            published_after_str = start_date.isoformat()
            published_before_str = end_date.isoformat()

            logger.info(
                f"获取频道 {channel_id} 在 {published_after_str} 到 {published_before_str} 的视频"
            )

            search_response = (
                self.service.search()
                .list(
                    part="snippet",
                    channelId=channel_id,
                    type="video",
                    publishedAfter=published_after_str,
                    publishedBefore=published_before_str,
                    maxResults=max_videos,
                    order="date",
                )
                .execute()
            )

            if not search_response.get("items"):
                logger.warning(f"频道 {channel_id} 在指定时间范围内没有视频")
                return []

            logger.info(f"找到 {len(search_response['items'])} 个视频")

            for item in search_response["items"]:
                if len(videos) >= max_videos:
                    break

                video_id = item["id"]["videoId"]
                video_title = item["snippet"]["title"]
                published_at_utc = datetime.fromisoformat(
                    item["snippet"]["publishedAt"].replace("Z", "+00:00")
                )
                published_at_eastern = DateUtils.to_eastern_timezone(published_at_utc)

                # 检查日期范围
                if start_date <= published_at_eastern <= end_date:
                    # 过滤直播内容
                    if not self._is_live_content(video_title, item["snippet"]):
                        video_url = f"https://www.youtube.com/watch?v={video_id}"
                        videos.append(
                            (video_url, video_title, published_at_eastern, item)
                        )
                        logger.info(
                            f"获取视频: {video_title}, 发布于 {published_at_eastern}"
                        )

            return videos

        except HttpError as e:
            logger.error(f"获取日期范围视频时发生HTTP错误 {e.resp.status}: {e.content}")
            raise
        except Exception as e:
            logger.error(f"获取日期范围视频时发生错误: {e}")
            raise
