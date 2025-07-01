"""
结果查询脚本 - 查询和导出分析结果
"""

import sys
import os
import argparse

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.results_query import ResultsQuery
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger

logger = setup_logger(__name__)


def main():
    """结果查询主函数"""
    parser = argparse.ArgumentParser(description="查询和导出分析结果")
    parser.add_argument(
        "--stock", help="股票代码，例如: AAPL, NVDA, SPY（默认为所有股票）"
    )
    parser.add_argument("--date", help="分析日期，格式: YYYY-MM-DD（默认为当日）")
    parser.add_argument("--no-details", action="store_true", help="不显示详细信息")
    parser.add_argument("--no-export", action="store_true", help="不导出到文件")

    args = parser.parse_args()

    try:
        # 创建查询器
        query = ResultsQuery()

        # 设置参数
        stock_symbol = args.stock
        daily_date = args.date
        show_details = not args.no_details
        export_file = not args.no_export

        # 如果没有指定日期，使用当日
        if not daily_date:
            daily_date = DateUtils.format_date(DateUtils.get_current_eastern_time())

        logger.info(f"查询分析结果")
        if stock_symbol:
            logger.info(f"股票代码: {stock_symbol}")
        logger.info(f"查询日期: {daily_date}")

        # 运行查询
        success = query.run(
            stock_symbol=stock_symbol,
            daily_date=daily_date,
            show_details=show_details,
            export_file=export_file,
        )

        if success:
            print(f"\n✅ 查询完成")
            if export_file:
                print(f"📁 结果已导出到 results/ 目录")
        else:
            print(f"\n❌ 未找到符合条件的结果")

        return success

    except Exception as e:
        logger.error(f"查询结果时发生错误: {e}")
        print(f"\n❌ 查询失败: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
