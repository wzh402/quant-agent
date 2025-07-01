#!/usr/bin/env python3
"""
历史数据批处理脚本 - 按交易日批量刷取历史数据
"""

import sys
import os
import argparse
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.config import Config
from core.youtube_pipeline import YouTubePipeline
from core.master_analyzer import MasterAnalyzer
from core.results_query import ResultsQuery
from utils.logger_config import setup_logger
from utils.date_utils import DateUtils

logger = setup_logger(__name__)


def process_single_trading_day(
    target_date: datetime,
    config: Config,
    skip_pipeline: bool = False,
    skip_master: bool = False,
) -> None:
    """处理单个交易日的数据

    Args:
        target_date: 目标交易日
        config: 配置对象
        skip_pipeline: 是否跳过YouTube Pipeline
        skip_master: 是否跳过主分析
    """
    date_str = DateUtils.format_date(target_date)
    logger.info(f"开始处理交易日: {date_str}")

    # 设置历史数据的日期范围
    start_date, end_date = DateUtils.get_historical_date_range(target_date)
    config.set_custom_date_range(
        DateUtils.format_datetime(start_date), DateUtils.format_datetime(end_date)
    )

    logger.info(
        f"日期范围: {DateUtils.format_datetime(start_date)} 到 {DateUtils.format_datetime(end_date)}"
    )

    # 步骤1：运行YouTube Pipeline（如果未跳过）
    if not skip_pipeline:
        logger.info(f"步骤1: 开始YouTube视频分析 - {date_str}")
        pipeline = YouTubePipeline(config)
        pipeline.run(mode="custom")
        logger.info(f"YouTube视频分析完成 - {date_str}")
    else:
        logger.info(f"跳过YouTube Pipeline - {date_str}")

    # 步骤2：运行Master Analyzer（如果未跳过）
    if not skip_master:
        logger.info(f"步骤2: 开始主分析 - {date_str}")
        analyzer = MasterAnalyzer(config)
        analyzer.run_custom_analysis(
            stock_symbols=config.stock_symbols, bloggers=config.channel_list
        )
        logger.info(f"主分析完成 - {date_str}")
    else:
        logger.info(f"跳过主分析 - {date_str}")

    # 步骤3：生成结果报告（仅在不跳过主分析时）
    if not skip_master:
        logger.info(f"步骤3: 生成结果报告 - {date_str}")
        query = ResultsQuery()
        query.run(show_details=True, export_file=True, daily_date=date_str)
        logger.info(f"结果报告生成完成 - {date_str}")

    logger.info(f"交易日 {date_str} 处理完成！")


def main():
    """历史数据批处理主流程"""
    parser = argparse.ArgumentParser(description="历史数据批处理脚本")
    parser.add_argument(
        "--start-date",
        required=True,
        help="开始日期，格式: YYYY-MM-DD",
    )
    parser.add_argument(
        "--end-date",
        required=True,
        help="结束日期，格式: YYYY-MM-DD",
    )
    parser.add_argument(
        "--stocks",
        nargs="+",
        help="指定股票代码列表 (默认使用配置中的股票列表)",
    )
    parser.add_argument(
        "--bloggers",
        nargs="+",
        help="指定博主列表 (默认使用配置中的博主列表)",
    )
    parser.add_argument(
        "--skip-pipeline",
        action="store_true",
        help="跳过YouTube Pipeline，仅运行主分析",
    )
    parser.add_argument(
        "--skip-master", action="store_true", help="跳过主分析，仅运行YouTube Pipeline"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="预览模式，只显示要处理的交易日，不实际执行",
    )

    args = parser.parse_args()

    # 解析日期
    start_date = DateUtils.parse_date_string(args.start_date, include_time=False)
    end_date = DateUtils.parse_date_string(args.end_date, include_time=False)

    # 获取指定范围内的交易日
    trading_days = DateUtils.get_trading_days_between(
        DateUtils.format_date(start_date), DateUtils.format_date(end_date)
    )

    if not trading_days:
        logger.error("指定日期范围内没有交易日")
        return

    logger.info(f"找到 {len(trading_days)} 个交易日需要处理")
    logger.info(
        f"日期范围: {DateUtils.format_date(trading_days[0])} 到 {DateUtils.format_date(trading_days[-1])}"
    )

    # 预览模式
    if args.dry_run:
        print("\n预览模式 - 要处理的交易日:")
        print("=" * 50)
        for i, trading_day in enumerate(trading_days, 1):
            print(
                f"{i:3d}. {DateUtils.format_date(trading_day)} (周{trading_day.weekday() + 1})"
            )
        print("=" * 50)
        print(f"总计: {len(trading_days)} 个交易日")
        return

    # 创建配置
    config = Config()

    # 设置自定义参数
    if args.stocks:
        config.stock_symbols = args.stocks
    if args.bloggers:
        config.channel_list = args.bloggers

    logger.info(f"使用股票列表: {config.stock_symbols}")
    logger.info(f"使用博主列表: {config.channel_list}")

    # 验证配置
    config.validate()

    # 处理每个交易日
    print(f"\n开始批处理历史数据...")
    print("=" * 80)

    for i, trading_day in enumerate(trading_days, 1):
        print(
            f"\n处理进度: {i}/{len(trading_days)} - {DateUtils.format_date(trading_day)}"
        )
        print("-" * 50)

        process_single_trading_day(
            trading_day,
            config,
            skip_pipeline=args.skip_pipeline,
            skip_master=args.skip_master,
        )
        print(f"✅ {DateUtils.format_date(trading_day)} 处理成功")

    # 最终结果
    print("\n" + "=" * 80)
    print("🎉 历史数据批处理完成！")
    print(
        f"📅 处理时间范围: {DateUtils.format_date(trading_days[0])} 到 {DateUtils.format_date(trading_days[-1])}"
    )
    print(f"📊 处理股票: {', '.join(config.stock_symbols)}")
    print(f"👥 处理博主: {', '.join(config.channel_list)}")
    print(f"✅ 成功: {len(trading_days)}/{len(trading_days)} 个交易日")

    if args.skip_pipeline:
        print("⏭️  跳过视频获取和分析")
    if args.skip_master:
        print("⏭️  跳过主分析和报告生成")

    print("=" * 80)


if __name__ == "__main__":
    main()
