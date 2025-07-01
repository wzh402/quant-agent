"""
重试工具模块 - 提供统一的重试装饰器
"""

import time
import sqlite3
from functools import wraps
from utils.logger_config import setup_logger
import random

logger = setup_logger(__name__)


def retry_with_exponential_backoff(max_retries: int = 3, base_delay: float = 30.0):
    """
    指数退避重试装饰器，适用于API调用

    Args:
        max_retries: 最大重试次数
        base_delay: 基础延迟时间（秒）
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(
                            f"函数 {func.__name__} 在 {max_retries} 次尝试后仍然失败: {e}"
                        )
                        raise e
                    delay = base_delay * (2**attempt)
                    logger.warning(
                        f"第 {attempt + 1} 次尝试失败: {e}, {delay:.1f}秒后重试"
                    )
                    time.sleep(delay)
            return None

        return wrapper

    return decorator


def retry_simple(max_retries: int = 3, min_delay: float = 0.2, max_delay: float = 1.0):
    """
    简单重试装饰器，适用于数据库操作

    Args:
        max_retries: 最大重试次数
        min_delay: 最小延迟时间（秒）
        max_delay: 最大延迟时间（秒）
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (sqlite3.OperationalError, sqlite3.DatabaseError) as e:
                    if attempt == max_retries - 1:
                        logger.error(
                            f"数据库操作 {func.__name__} 在 {max_retries} 次尝试后仍然失败: {e}"
                        )
                        raise e
                    delay = random.uniform(min_delay, max_delay)
                    logger.warning(
                        f"数据库操作第 {attempt + 1} 次尝试失败: {e}, {delay:.2f}秒后重试"
                    )
                    time.sleep(delay)
                except Exception as e:
                    # 对于非数据库错误，直接抛出
                    raise e
            return None

        return wrapper

    return decorator


def retry_on_failure(max_retries: int = 3, delay: float = 10.0):
    """
    通用重试装饰器，适用于网络API调用

    Args:
        max_retries: 最大重试次数
        delay: 基础延迟时间（秒）
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(
                            f"函数 {func.__name__} 在 {max_retries} 次尝试后仍然失败: {e}"
                        )
                        raise e
                    logger.warning(f"第 {attempt + 1} 次尝试失败: {e}")
                    time.sleep(delay * (2**attempt))
            return None

        return wrapper

    return decorator


def retry_with_smart_backoff(
    max_retries: int = 3, base_delay: float = 30.0, stop_on_conditions: list = None
):
    """
    智能指数退避重试装饰器，可以根据错误类型决定是否继续重试

    Args:
        max_retries: 最大重试次数
        base_delay: 基础延迟时间（秒）
        stop_on_conditions: 不重试的错误条件列表，每个条件是一个函数，接收异常对象返回布尔值
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    # 检查是否应该停止重试
                    if stop_on_conditions:
                        for condition in stop_on_conditions:
                            if condition(e):
                                logger.error(
                                    f"函数 {func.__name__} 遇到不可重试的错误: {e}"
                                )
                                raise e

                    if attempt == max_retries - 1:
                        logger.error(
                            f"函数 {func.__name__} 在 {max_retries} 次尝试后仍然失败: {e}"
                        )
                        raise e
                    delay = base_delay * (2**attempt)
                    logger.warning(
                        f"第 {attempt + 1} 次尝试失败: {e}, {delay:.1f}秒后重试"
                    )
                    time.sleep(delay)
            return None

        return wrapper

    return decorator
