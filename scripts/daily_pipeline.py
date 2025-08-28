"""
每日运行脚本 - 自动执行完整的分析流程
"""

import sys
import os
import argparse
from typing import List, Dict, Any
from datetime import timedelta, datetime

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.config import Config
from core.youtube_pipeline import YouTubePipeline
from core.master_analyzer import MasterAnalyzer
from core.results_query import ResultsQuery
from core.database import DatabaseManager
from services.feishu_notifier import FeishuService
from utils.logger_config import setup_logger
from utils.date_utils import DateUtils
from utils.file_utils import FileUtils

logger = setup_logger(__name__)


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description="每日分析流程脚本")
    parser.add_argument(
        "--skip-youtube", action="store_true", help="跳过YouTube视频分析步骤"
    )
    parser.add_argument(
        "--skip-master", action="store_true", help="跳过主分析和结果报告生成"
    )
    parser.add_argument("--skip-feishu", action="store_true", help="跳过飞书通知")
    parser.add_argument(
        "--feishu-mode",
        choices=["card", "file", "both"],
        default="file",
        help="飞书通知模式：card(仅卡片), file(仅文件), both(卡片+文件，默认)",
    )
    parser.add_argument(
        "--force-run", action="store_true", help="强制运行，忽略交易日检查"
    )
    return parser.parse_args()


def adjust_args_for_trading_day(args) -> None:
    """根据交易日情况调整执行参数"""
    # 如果用户强制运行，则不做任何调整
    if args.force_run:
        logger.info("使用 --force-run 参数，忽略交易日检查")
        return

    # 检查今天是否为交易日
    is_trading_day = DateUtils.is_trading_day()
    current_date = DateUtils.format_date(DateUtils.get_current_eastern_time())

    if is_trading_day:
        logger.info(f"今日 ({current_date}) 是交易日，执行完整分析流程")
    else:
        logger.info(f"今日 ({current_date}) 不是交易日，自动跳过主分析和飞书通知")
        # 非交易日时自动跳过主分析和飞书通知
        args.skip_master = True
        args.skip_feishu = True


def execute_pipeline_steps(config: Config, args) -> bool:
    """执行分析流程的各个步骤"""
    # 步骤1：运行YouTube Pipeline（如果未跳过）
    if not args.skip_youtube:
        logger.info("步骤1: 开始YouTube视频分析...")
        pipeline = YouTubePipeline(config)
        if not pipeline.run(mode="daily"):
            logger.error("YouTube Pipeline运行失败")
            return False
        logger.info("YouTube视频分析完成")
    else:
        logger.info("跳过YouTube视频分析步骤")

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

    # 步骤4：发送飞书通知（如果启用）
    if not args.skip_feishu:
        logger.info("步骤4: 发送飞书通知...")
        if _send_feishu_notification(config, args):
            logger.info("飞书通知发送完成")
        else:
            logger.warning("飞书通知发送失败")

    return True


def print_execution_summary(args) -> None:
    """打印执行摘要"""
    print("\n" + "=" * 80)
    print("🎉 每日分析流程执行完成！")

    if not args.skip_youtube:
        print("✅ 视频获取和分析 - 完成")
    else:
        print("⏭️ 视频获取和分析 - 已跳过")

    if not args.skip_master:
        print("✅ 主分析聚合 - 完成")
        print("✅ 结果报告生成 - 完成")
        print("📁 结果文件已保存到 results/ 目录")
    else:
        print("⏭️ 主分析聚合 - 已跳过")
        print("⏭️ 结果报告生成 - 已跳过")

    if not args.skip_feishu:
        print(f"✅ 飞书通知（{args.feishu_mode}模式） - 完成")
    else:
        print(f"⏭️ 飞书通知（{args.feishu_mode}模式） - 已跳过")

    print("=" * 80)


def main():
    """每日自动运行主流程"""
    args = parse_arguments()
    logger.info("开始每日自动分析流程")

    try:
        # 根据交易日情况调整执行参数
        adjust_args_for_trading_day(args)

        # 创建并验证配置
        config = Config()
        if not config.validate():
            logger.error("配置验证失败")
            return False

        # 执行分析流程
        if not execute_pipeline_steps(config, args):
            return False

        # 打印执行摘要
        logger.info("每日自动分析流程完成！")
        print_execution_summary(args)
        return True

    except Exception as e:
        logger.error(f"每日分析流程执行失败: {e}")
        print(f"\n❌ 每日分析流程执行失败: {e}")
        return False


def _get_today_analysis_results() -> List[Dict[str, Any]]:
    """获取今日的分析结果

    Returns:
        List[Dict[str, Any]]: 今日的分析结果列表
    """
    db_manager = DatabaseManager()
    current_date = DateUtils.format_date(DateUtils.get_current_eastern_time())
    return db_manager.get_master_results(daily_date=current_date)


def _send_feishu_notification(config: Config, args) -> bool:
    """
    发送飞书通知

    Args:
        config: 配置对象
        args: 命令行参数对象

    Returns:
        bool: 发送是否成功
    """
    try:
        # 获取今日分析结果
        results = _get_today_analysis_results()

        # 根据模式决定是否需要结果数据
        if args.feishu_mode in ["card", "both"] and not results:
            logger.warning("没有今日分析结果，无法发送飞书卡片")
            if args.feishu_mode == "card":
                return False

        # 创建飞书服务
        feishu_service = FeishuService(
            webhook_url=config.feishu_webhook_url,
            app_id=config.feishu_app_id,
            app_secret=config.feishu_app_secret,
            receive_id=config.feishu_receive_id,
        )

        success = False

        # 发送卡片
        if args.feishu_mode in ["card", "both"]:
            if not config.feishu_webhook_url:
                logger.error("未配置飞书Webhook URL，无法发送卡片")
                if args.feishu_mode == "card":
                    return False
            elif results:
                if feishu_service.send_analysis_card(results):
                    logger.info("已发送分析报告卡片到飞书")
                    success = True
                else:
                    logger.warning("分析报告卡片发送失败")

        # 发送文件
        if args.feishu_mode in ["file", "both"]:
            if not all(
                [
                    config.feishu_app_id,
                    config.feishu_app_secret,
                    config.feishu_receive_id,
                ]
            ):
                logger.error("未配置飞书企业应用信息，无法发送文件")
                if args.feishu_mode == "file":
                    return False
            else:
                # 获取今日结果文件
                current_date = DateUtils.format_date(
                    DateUtils.get_current_eastern_time()
                )
                result_file = FileUtils.get_latest_result_file(target_date=current_date)

                if result_file:
                    if feishu_service.send_analysis_file(result_file, results):
                        logger.info("已发送分析报告文件到飞书")
                        success = True
                    else:
                        logger.warning("分析报告文件发送失败")
                else:
                    logger.warning(f"没有找到今日({current_date})的结果文件")
                    if args.feishu_mode == "file":
                        return False

        return success

    except Exception as e:
        logger.error(f"发送飞书通知时发生错误: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
