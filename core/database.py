"""
数据库管理类 - 统一管理数据库操作
"""

import os
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger
from utils.retry_utils import retry_simple

logger = setup_logger(__name__)


class DatabaseManager:
    """数据库管理类，提供统一的数据库操作接口"""

    def __init__(self, db_dir: str = "db", db_name: str = "youtube_analysis.db"):
        self.db_dir = db_dir
        self.db_path = os.path.join(db_dir, db_name)
        self._ensure_db_directory()

    def _ensure_db_directory(self):
        """确保数据库目录存在"""
        os.makedirs(self.db_dir, exist_ok=True)

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()

    def init_tables(self):
        """初始化所有数据表"""
        with self.get_connection() as conn:
            c = conn.cursor()

            # 分析结果表
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_result (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_url TEXT,
                    blogger_name TEXT,
                    video_date TEXT,
                    news_event TEXT,
                    news_event_date TEXT,
                    author_opinion TEXT,
                    stock_symbol TEXT,
                    author_prediction TEXT,
                    impact_timeframe TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    deleted INTEGER DEFAULT 0
                )
            """
            )

            # 主分析结果表
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS master_result (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stock_symbol TEXT NOT NULL,
                    total_score REAL NOT NULL,
                    score_dict TEXT NOT NULL,
                    cluster_data TEXT NOT NULL,
                    meta_data TEXT NOT NULL,
                    daily_date TEXT NOT NULL,
                    created_at TEXT,
                    updated_at TEXT,
                    deleted INTEGER DEFAULT 0
                )
            """
            )

            # 频道管理表
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS channel_management (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_name TEXT NOT NULL,
                    channel_symbol TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    description TEXT,
                    homepage_url TEXT,
                    update_frequency TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    deleted INTEGER DEFAULT 0
                )
            """
            )

            # 视频管理表
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS video_management (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_url TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    video_title TEXT NOT NULL,
                    video_date TEXT NOT NULL,
                    item TEXT NOT NULL,
                    created_at TEXT,
                    updated_at TEXT,
                    deleted INTEGER DEFAULT 0
                )
            """
            )

            conn.commit()
            logger.info("数据库表初始化完成")

    @retry_simple(max_retries=5, min_delay=0.2, max_delay=1.0)
    def insert_analysis_results(self, results: List[Dict[str, Any]]):
        """批量插入分析结果"""
        if not results:
            return

        with self.get_connection() as conn:
            c = conn.cursor()
            now = DateUtils.format_datetime(DateUtils.get_current_eastern_time())

            for item in results:
                # 标记旧记录为删除
                c.execute(
                    """
                    UPDATE analysis_result SET deleted=1, updated_at=?
                    WHERE video_url=? AND blogger_name=? AND deleted=0 AND created_at < ? AND video_date=?
                """,
                    (
                        now,
                        item.get("video_url", ""),
                        item.get("blogger_name", ""),
                        now,
                        item.get("video_date", ""),
                    ),
                )

                # 插入新记录
                c.execute(
                    """
                    INSERT INTO analysis_result (
                        video_url, blogger_name, video_date, news_event, news_event_date,
                        author_opinion, stock_symbol, author_prediction, impact_timeframe,
                        created_at, updated_at, deleted
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                    (
                        item.get("video_url", ""),
                        item.get("blogger_name", ""),
                        item.get("video_date", ""),
                        item.get("news_event", ""),
                        item.get("news_event_date", ""),
                        item.get("author_opinion", ""),
                        item.get("stock_symbol", ""),
                        item.get("author_prediction", ""),
                        item.get("impact_timeframe", ""),
                        now,
                        now,
                    ),
                )

            conn.commit()
            logger.info(f"成功插入 {len(results)} 条分析结果")

    @retry_simple(max_retries=5, min_delay=0.2, max_delay=1.0)
    def insert_master_result(self, result_data: Dict[str, Any]):
        """插入主分析结果"""
        with self.get_connection() as conn:
            c = conn.cursor()
            now = DateUtils.format_datetime(DateUtils.get_current_eastern_time())

            # 标记旧记录为删除
            c.execute(
                """
                UPDATE master_result SET deleted=1, updated_at=?
                WHERE stock_symbol=? AND daily_date=? AND deleted=0
            """,
                (now, result_data["stock_symbol"], result_data["daily_date"]),
            )

            # 插入新记录
            c.execute(
                """
                INSERT INTO master_result (
                    stock_symbol, total_score, score_dict, cluster_data, meta_data, daily_date,
                    created_at, updated_at, deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
                (
                    result_data["stock_symbol"],
                    result_data["total_score"],
                    result_data["score_dict"],
                    result_data["cluster_data"],
                    result_data["meta_data"],
                    result_data["daily_date"],
                    now,
                    now,
                ),
            )

            conn.commit()
            logger.info(f"成功插入股票 {result_data['stock_symbol']} 的主分析结果")

    @retry_simple(max_retries=5, min_delay=0.2, max_delay=1.0)
    def insert_video(self, video_data: Dict[str, Any]):
        """插入视频数据"""
        with self.get_connection() as conn:
            c = conn.cursor()
            now = DateUtils.format_datetime(DateUtils.get_current_eastern_time())

            # 如果视频已存在，则跳过
            c.execute(
                """
                SELECT 1 FROM video_management 
                WHERE video_url=? AND channel_id=? AND deleted=0
            """,
                (video_data["video_url"], video_data["channel_id"]),
            )

            if c.fetchone():
                logger.info(f"视频 {video_data['video_url']} 已存在，跳过视频信息存储")
                return

            # 标记旧记录为删除
            # c.execute("""
            #     UPDATE video_management SET deleted=1, updated_at=?
            #     WHERE video_url=? AND deleted=0
            # """, (now, video_data['video_url']))

            # 插入新记录
            c.execute(
                """
                INSERT INTO video_management (
                    video_url, channel_id, video_title, video_date, item,
                    created_at, updated_at, deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
                (
                    video_data["video_url"],
                    video_data["channel_id"],
                    video_data["video_title"],
                    video_data["video_date"],
                    video_data["item"],
                    now,
                    now,
                ),
            )

            conn.commit()

    def get_channel_id_by_symbol(self, channel_symbol: str) -> Optional[str]:
        """根据频道符号获取频道ID"""
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT channel_id FROM channel_management
                WHERE channel_symbol=? AND deleted=0
                LIMIT 1
            """,
                (channel_symbol,),
            )

            result = c.fetchone()
            return result[0] if result else None

    def is_video_analyzed(self, video_url: str) -> bool:
        """检查视频是否已被分析"""
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT 1 FROM analysis_result 
                WHERE video_url = ? AND deleted = 0 
                LIMIT 1
            """,
                (video_url,),
            )

            return c.fetchone() is not None

    def get_videos_from_db(
        self, channel_id: str, start_date: datetime, end_date: datetime
    ) -> List[Tuple[str, str, datetime]]:
        """从数据库获取视频信息"""
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT video_url, video_title, video_date, item FROM video_management
                WHERE channel_id=? AND DATE(video_date) BETWEEN DATE(?) AND DATE(?) 
                AND deleted=0
                ORDER BY video_date DESC
            """,
                (
                    channel_id,
                    DateUtils.format_datetime(start_date),
                    DateUtils.format_datetime(end_date),
                ),
            )

            results = []
            for row in c.fetchall():
                video_url, video_title, video_date_str, item = row
                video_date = DateUtils.parse_date_string(video_date_str)
                results.append((video_url, video_title, video_date, item))

            return results

    def get_analysis_data(
        self, stock_symbols: List[str], start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """获取分析数据"""
        with self.get_connection() as conn:
            c = conn.cursor()

            placeholders = ",".join(["?" for _ in stock_symbols])
            query = f"""
                SELECT video_url, blogger_name, video_date, news_event, news_event_date,
                       author_opinion, stock_symbol, author_prediction, impact_timeframe
                FROM analysis_result
                WHERE DATE(video_date) BETWEEN ? AND ?
                AND stock_symbol IN ({placeholders})
                AND deleted = 0
                ORDER BY stock_symbol, blogger_name, video_date
            """

            params = [start_date, end_date] + stock_symbols
            c.execute(query, params)

            columns = [
                "video_url",
                "blogger_name",
                "video_date",
                "news_event",
                "news_event_date",
                "author_opinion",
                "stock_symbol",
                "author_prediction",
                "impact_timeframe",
            ]

            results = []
            for row in c.fetchall():
                results.append(dict(zip(columns, row)))

            return results

    def get_master_results(
        self, stock_symbol: Optional[str] = None, daily_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """获取主分析结果"""
        with self.get_connection() as conn:
            c = conn.cursor()

            query = "SELECT * FROM master_result WHERE deleted=0"
            params = []

            if stock_symbol:
                query += " AND stock_symbol=?"
                params.append(stock_symbol)

            if daily_date:
                query += " AND daily_date=?"
                params.append(daily_date)

            query += " ORDER BY daily_date DESC, total_score DESC"

            c.execute(query, params)

            columns = [
                "id",
                "stock_symbol",
                "total_score",
                "score_dict",
                "cluster_data",
                "meta_data",
                "daily_date",
                "created_at",
                "updated_at",
                "deleted",
            ]

            results = []
            for row in c.fetchall():
                results.append(dict(zip(columns, row)))

            return results
