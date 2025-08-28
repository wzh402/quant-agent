"""
文件工具类 - 提供文件操作相关的实用函数
"""

import os
import glob
from typing import Optional
from datetime import datetime
from utils.logger_config import setup_logger
from utils.date_utils import DateUtils

logger = setup_logger(__name__)


class FileUtils:
    """文件操作工具类"""

    @staticmethod
    def get_latest_result_file(
        results_dir: str = None, target_date: str = None
    ) -> Optional[str]:
        """
        获取最新的结果文件路径

        Args:
            results_dir: 结果文件目录，默认为项目根目录下的results
            target_date: 目标日期，格式YYYY-MM-DD，默认为当前东部时间日期

        Returns:
            最新结果文件的完整路径，如果没有找到则返回None
        """
        # 确定结果目录
        if not results_dir:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            results_dir = os.path.join(project_root, "results")

        if not os.path.exists(results_dir):
            logger.error(f"结果目录不存在: {results_dir}")
            return None

        # 确定目标日期
        if not target_date:
            target_date = DateUtils.format_date(DateUtils.get_current_eastern_time())

        # 构造文件模式
        file_pattern = os.path.join(results_dir, f"result_{target_date}*.txt")

        # 搜索匹配的文件
        matching_files = glob.glob(file_pattern)

        if not matching_files:
            logger.warning(f"没有找到日期为 {target_date} 的结果文件")
            return None

        # 如果有多个文件，选择最新的（按修改时间）
        latest_file = max(matching_files, key=os.path.getmtime)
        logger.info(f"找到结果文件: {latest_file}")
        return latest_file

    @staticmethod
    def ensure_directory_exists(directory_path: str) -> bool:
        """
        确保目录存在，如果不存在则创建

        Args:
            directory_path: 目录路径

        Returns:
            是否成功创建或目录已存在
        """
        try:
            os.makedirs(directory_path, exist_ok=True)
            return True
        except Exception as e:
            logger.error(f"创建目录失败: {directory_path}, 错误: {e}")
            return False

    @staticmethod
    def get_file_size_mb(file_path: str) -> float:
        """
        获取文件大小（MB）

        Args:
            file_path: 文件路径

        Returns:
            文件大小（MB），如果文件不存在返回0
        """
        try:
            if os.path.exists(file_path):
                size_bytes = os.path.getsize(file_path)
                return round(size_bytes / (1024 * 1024), 2)
            return 0
        except Exception as e:
            logger.error(f"获取文件大小失败: {file_path}, 错误: {e}")
            return 0

    @staticmethod
    def is_file_recent(file_path: str, hours: int = 24) -> bool:
        """
        检查文件是否是最近创建的

        Args:
            file_path: 文件路径
            hours: 小时数，默认24小时

        Returns:
            文件是否在指定小时内创建
        """
        try:
            if not os.path.exists(file_path):
                return False

            file_mtime = os.path.getmtime(file_path)
            current_time = datetime.now().timestamp()
            time_diff_hours = (current_time - file_mtime) / 3600

            return time_diff_hours <= hours
        except Exception as e:
            logger.error(f"检查文件时间失败: {file_path}, 错误: {e}")
            return False
