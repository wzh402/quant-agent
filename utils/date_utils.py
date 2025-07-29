"""
日期工具类 - 统一管理时区和日期操作
"""

from datetime import datetime, timedelta
import pytz
from typing import Tuple, List
import pandas_market_calendars as mcal


class DateUtils:
    """日期工具类，提供统一的时区处理和日期计算功能"""

    EASTERN_TZ = pytz.timezone("America/New_York")

    @classmethod
    def get_current_eastern_time(cls) -> datetime:
        """获取当前美东时间"""
        return datetime.now(cls.EASTERN_TZ)

    @classmethod
    def get_previous_trading_day(cls, from_date: datetime = None) -> datetime:
        """获取指定日期的上一个美股交易日

        Args:
            from_date: 参考日期，默认为当前美东时间

        Returns:
            上一个美股交易日的开始时间（00:00:00）
        """
        if from_date is None:
            from_date = cls.get_current_eastern_time()

        # 使用 pandas_market_calendars 获取精确的交易日
        nyse = mcal.get_calendar("NYSE")
        # 获取过去30天的交易日（确保能找到上一个交易日）
        end_date = from_date.date()
        start_date = end_date - timedelta(days=30)

        trading_days = nyse.valid_days(start_date=start_date, end_date=end_date)

        # 找到小于当前日期的最近交易日
        current_date = from_date.date()
        for trading_day in reversed(trading_days):
            trading_date = trading_day.date()
            if trading_date < current_date:
                # 转换为美东时区的开始时间
                return cls.EASTERN_TZ.localize(
                    datetime.combine(trading_date, datetime.min.time())
                )

        # 如果没有找到，返回30天前的第一个交易日
        if len(trading_days) > 0:
            first_trading_day = trading_days[0].date()
            return cls.EASTERN_TZ.localize(
                datetime.combine(first_trading_day, datetime.min.time())
            )

        # 最后的备用方案：返回一周前
        fallback_date = current_date - timedelta(days=7)
        return cls.EASTERN_TZ.localize(
            datetime.combine(fallback_date, datetime.min.time())
        )

    @classmethod
    def get_daily_date_range(cls) -> Tuple[datetime, datetime]:
        """获取每日运行的日期范围：上一个美股交易日开始时间到当日凌晨4点"""
        now = cls.get_current_eastern_time()

        # 当日结束时间 04:00:00
        end_date = now.replace(hour=4, minute=0, second=0, microsecond=0)

        # 上一个美股交易日开始时间 00:00:00
        start_date = cls.get_previous_trading_day(now)

        return start_date, end_date

    @classmethod
    def parse_date_string(cls, date_str: str, include_time: bool = True) -> datetime:
        """解析日期字符串为美东时区的datetime对象"""
        if include_time:
            try:
                # 尝试解析完整时间格式
                dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                # 如果失败，尝试仅日期格式，设置为当天开始时间
                dt = datetime.strptime(date_str, "%Y-%m-%d")
                dt = dt.replace(hour=0, minute=0, second=0)
        else:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            dt = dt.replace(hour=0, minute=0, second=0)

        # 添加美东时区
        return cls.EASTERN_TZ.localize(dt)

    @classmethod
    def to_eastern_timezone(cls, dt: datetime) -> datetime:
        """将datetime对象转换为美东时区"""
        if dt.tzinfo is None:
            return cls.EASTERN_TZ.localize(dt)
        return dt.astimezone(cls.EASTERN_TZ)

    @classmethod
    def format_datetime(cls, dt: datetime) -> str:
        """格式化datetime为字符串"""
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    @classmethod
    def format_date(cls, dt: datetime) -> str:
        """格式化datetime为日期字符串"""
        return dt.strftime("%Y-%m-%d")

    @classmethod
    def get_historical_date_range(
        cls, target_date: datetime = None
    ) -> Tuple[datetime, datetime]:
        """获取历史数据分析的日期范围：上一个交易日开始时间到当日凌晨4点

        Args:
            target_date: 目标日期，默认为当前美东时间

        Returns:
            (start_date, end_date) 元组
        """
        if target_date is None:
            target_date = cls.get_current_eastern_time()

        # 当日凌晨4点作为结束时间
        end_date = target_date.replace(hour=4, minute=0, second=0, microsecond=0)

        # 上一个美股交易日开始时间 00:00:00
        start_date = cls.get_previous_trading_day(target_date)

        return start_date, end_date

    @classmethod
    def is_trading_day(cls, target_date: datetime = None) -> bool:
        """判断指定日期是否为美股交易日

        Args:
            target_date: 目标日期，默认为当前美东时间

        Returns:
            bool: 是否为交易日
        """
        if target_date is None:
            target_date = cls.get_current_eastern_time()

        # 使用 pandas_market_calendars 判断是否为交易日
        nyse = mcal.get_calendar("NYSE")
        target_date_str = target_date.date()
        trading_days = nyse.valid_days(
            start_date=target_date_str, end_date=target_date_str
        )

        return len(trading_days) > 0

    @classmethod
    def get_trading_days_between(cls, start_date: str, end_date: str) -> List[datetime]:
        """获取指定日期范围内的所有美股交易日

        Args:
            start_date: 开始日期字符串 (YYYY-MM-DD)
            end_date: 结束日期字符串 (YYYY-MM-DD)

        Returns:
            交易日列表
        """
        start_dt = cls.parse_date_string(start_date, include_time=False)
        end_dt = cls.parse_date_string(end_date, include_time=False)

        # 使用 pandas_market_calendars 获取交易日
        nyse = mcal.get_calendar("NYSE")
        trading_days = nyse.valid_days(
            start_date=start_dt.date(), end_date=end_dt.date()
        )

        # 转换为美东时区的datetime对象列表
        result = []
        for trading_day in trading_days:
            trading_date = trading_day.date()
            dt = cls.EASTERN_TZ.localize(
                datetime.combine(trading_date, datetime.min.time())
            )
            result.append(dt)

        return result
