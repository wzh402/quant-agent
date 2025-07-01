"""
每日运行脚本 - 自动执行完整的分析流程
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

logger = setup_logger(__name__)


def main():
    """每日自动运行主流程"""
    parser = argparse.ArgumentParser(description="每日分析流程脚本")
    parser.add_argument(
        "--skip-master", action="store_true", help="跳过主分析和结果报告生成"
    )

    args = parser.parse_args()

    logger.info("开始每日自动分析流程")

    try:
        # 创建配置
        config = Config()

        # 验证配置
        if not config.validate():
            logger.error("配置验证失败")
            return False

        # 步骤1：运行YouTube Pipeline（获取视频并分析）
        logger.info("步骤1: 开始YouTube视频分析...")
        pipeline = YouTubePipeline(config)
        if not pipeline.run(mode="daily"):
            logger.error("YouTube Pipeline运行失败")
            return False

        logger.info("YouTube视频分析完成")

        # 步骤2：运行Master Analyzer（如果未跳过）
        if not args.skip_master:
            logger.info("步骤2: 开始主分析...")
            analyzer = MasterAnalyzer(config)
            if not analyzer.run_daily_analysis():
                logger.error("主分析运行失败")
                return False
            logger.info("主分析完成")

            # 步骤3：生成结果报告
            logger.info("步骤3: 生成结果报告...")
            query = ResultsQuery()
            if not query.run(show_details=True, export_file=True):
                logger.warning("结果报告生成失败")
            else:
                logger.info("结果报告生成完成")
        else:
            logger.info("跳过主分析和结果报告生成")

        logger.info("每日自动分析流程完成！")
        print("\n" + "=" * 80)
        print("🎉 每日分析流程执行完成！")
        print("✅ 视频获取和分析 - 完成")

        if not args.skip_master:
            print("✅ 主分析聚合 - 完成")
            print("✅ 结果报告生成 - 完成")
            print("📁 结果文件已保存到 results/ 目录")

        print("=" * 80)

        return True

    except Exception as e:
        logger.error(f"每日分析流程执行失败: {e}")
        print(f"\n❌ 每日分析流程执行失败: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
