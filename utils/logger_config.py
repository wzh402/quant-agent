import os
import logging
from datetime import datetime


def setup_logger(name: str = None) -> logging.Logger:
    """设置并返回配置好的logger实例"""
    # 确保log目录存在
    os.makedirs("log", exist_ok=True)

    # 如果日志系统还没有配置过，则进行配置
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(
                    f'log/video_analysis_{datetime.now().strftime("%Y%m%d")}.log'
                ),
                logging.StreamHandler(),
            ],
        )

    # 返回指定名称的logger，如果没有指定名称则使用调用模块的名称
    return logging.getLogger(name)
