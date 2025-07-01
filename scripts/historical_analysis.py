"""
历史数据分析脚本 - 手动指定日期范围进行分析
"""

import sys
import os
import argparse

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.config import Config
from core.youtube_pipeline import YouTubePipeline
from core.master_analyzer import MasterAnalyzer
from core.results_query import ResultsQuery
from utils.logger_config import setup_logger
from utils.date_utils import DateUtils

logger = setup_logger(__name__)


def main():
    """历史数据分析主流程"""
    # 先创建配置以获取默认值
    config = Config()

    parser = argparse.ArgumentParser(description="历史数据分析脚本")
    parser.add_argument(
        "--start-date",
        help="开始日期，格式: YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS (默认使用配置中的值)",
    )
    parser.add_argument(
        "--end-date",
        help="结束日期，格式: YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS (默认使用配置中的值)",
    )
    parser.add_argument(
        "--stocks",
        nargs="+",
        default=config.stock_symbols,
        help=f"指定股票代码列表 (默认: {config.stock_symbols})",
    )
    parser.add_argument(
        "--bloggers",
        nargs="+",
        default=config.channel_list,
        help=f"指定博主列表 (默认: {config.channel_list})",
    )
    parser.add_argument(
        "--video-source",
        choices=["api", "database"],
        default=config.video_source,
        help=f"视频数据源 (默认: {config.video_source})",
    )
    parser.add_argument(
        "--skip-pipeline",
        action="store_true",
        help="跳过YouTube Pipeline，仅运行主分析",
    )
    parser.add_argument(
        "--skip-master", action="store_true", help="跳过主分析，仅运行YouTube Pipeline"
    )

    args = parser.parse_args()

    start_date_args = (
        DateUtils.parse_date_string(args.start_date) if args.start_date else None
    )
    end_date_args = (
        DateUtils.parse_date_string(args.end_date) if args.end_date else None
    )
    # 处理日期参数：如果未指定则使用配置默认值
    start_date = args.start_date or str(config._custom_start_date)
    end_date = args.end_date or str(config._custom_end_date)

    logger.info(f"开始历史数据分析: {start_date} 到 {end_date}")

    try:
        # 设置自定义参数
        if args.start_date or args.end_date:
            config.set_custom_date_range(start_date, end_date)
        config.video_source = args.video_source
        config.stock_symbols = args.stocks
        config.channel_list = args.bloggers

        logger.info(f"使用股票列表: {args.stocks}")
        logger.info(f"使用博主列表: {args.bloggers}")

        # 验证配置
        if not config.validate():
            logger.error("配置验证失败")
            return False

        # # 步骤1：运行YouTube Pipeline（如果未跳过）
        # if not args.skip_pipeline:
        #     logger.info("步骤1: 开始YouTube视频分析...")
        #     pipeline = YouTubePipeline(config)
        #     if not pipeline.run(mode='custom'):
        #         logger.error("YouTube Pipeline运行失败")
        #         return False
        #     logger.info("YouTube视频分析完成")
        # else:
        #     logger.info("跳过YouTube Pipeline")

        # 步骤2：运行Master Analyzer（如果未跳过）
        if not args.skip_master:
            logger.info("步骤2: 开始主分析...")
            analyzer = MasterAnalyzer(config)

            # 运行自定义分析
            if not analyzer.run_custom_analysis(
                start_date, end_date, stock_symbols=args.stocks, bloggers=args.bloggers
            ):
                logger.error("主分析运行失败")
                return False
            logger.info("主分析完成")
        else:
            logger.info("跳过主分析")

        # 步骤3：生成结果报告
        logger.info("步骤3: 生成结果报告...")
        query = ResultsQuery()

        # 使用结束日期作为查询日期
        end_date_only = end_date.split(" ")[0]  # 只取日期部分

        if not query.run(show_details=True, export_file=True, daily_date=end_date_only):
            logger.warning("结果报告生成失败")
        else:
            logger.info("结果报告生成完成")

        logger.info("历史数据分析流程完成！")
        print("\n" + "=" * 80)
        print("🎉 历史数据分析流程执行完成！")
        print(f"📅 分析时间范围: {start_date} 到 {end_date}")
        print(f"📊 分析股票: {', '.join(args.stocks)}")
        print(f"👥 分析博主: {', '.join(args.bloggers)}")
        print(f"📡 数据源: {args.video_source}")

        if not args.skip_pipeline:
            print("✅ 视频获取和分析 - 完成")
        if not args.skip_master:
            print("✅ 主分析聚合 - 完成")
        # print("✅ 结果报告生成 - 完成")
        # print("📁 结果文件已保存到 results/ 目录")
        print("=" * 80)

        return True

    except Exception as e:
        logger.error(f"历史数据分析流程执行失败: {e}")
        print(f"\n❌ 历史数据分析流程执行失败: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
