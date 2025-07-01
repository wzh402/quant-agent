"""
主分析器 - 聚合多个博主观点进行综合分析
"""

import json
from datetime import datetime, timedelta
from typing import List, Dict, Any
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from config.config import Config
from core.database import DatabaseManager
from core.gemini_client import GeminiClient
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger

logger = setup_logger(__name__)


class MasterAnalyzer:
    """主分析器，负责聚合和分析多个博主的观点"""

    def __init__(self, config: Config):
        self.config = config
        self.db_manager = DatabaseManager()
        self.gemini_client = None

    def initialize(self) -> bool:
        """初始化服务"""
        self.db_manager.init_tables()
        self.gemini_client = GeminiClient(self.config.gemini_model)

        if not self.gemini_client.client:
            return False

        logger.info("主分析器初始化成功")
        return True

    def run(
        self,
        mode: str = "daily",
        stock_symbols: List[str] = None,
        bloggers: List[str] = None,
    ) -> bool:
        """
        运行主分析流程

        Args:
            mode: 'daily' 表示每日自动模式, 'custom' 表示手动模式
            stock_symbols: 指定股票列表（可选）
            bloggers: 指定博主列表（可选）
        """
        if not self.initialize():
            return False

        # 获取分析参数
        start_date, end_date = self.config.get_date_range(mode)
        daily_date = DateUtils.format_date(end_date)

        # 使用指定的股票列表或配置中的默认列表
        target_stocks = stock_symbols or self.config.stock_symbols

        logger.info(f"开始主分析")
        logger.info(
            f"时间范围: {DateUtils.format_datetime(start_date)} 到 {DateUtils.format_datetime(end_date)}"
        )
        logger.info(f"分析股票: {target_stocks}")
        if bloggers:
            logger.info(f"指定博主: {bloggers}")

        # 获取分析数据
        raw_data = self._get_analysis_data(
            target_stocks,
            DateUtils.format_date(start_date),
            DateUtils.format_date(end_date),
            bloggers,
        )

        if not raw_data:
            logger.warning("未找到符合条件的分析数据")
            return False

        logger.info(f"获取到 {len(raw_data)} 条原始数据")

        # 按股票分组并分析
        grouped_data = self._group_data_by_stock_and_blogger(raw_data)

        # 使用多线程处理股票分析
        success_count = self._analyze_stocks_parallel(grouped_data, daily_date)
        total_stocks = len(grouped_data)

        logger.info(f"主分析完成！成功分析 {success_count}/{total_stocks} 个股票")
        return success_count > 0

    def _get_analysis_data(
        self,
        stock_symbols: List[str],
        start_date: str,
        end_date: str,
        bloggers: List[str] = None,
    ) -> List[Dict[str, Any]]:
        """获取分析数据，支持博主筛选"""
        data = self.db_manager.get_analysis_data(stock_symbols, start_date, end_date)

        # 如果某个股票没有数据，则向前继续查找一天的数据
        # for stock_symbol in stock_symbols:
        #     if not any(item["stock_symbol"] == stock_symbol for item in data):
        #         logger.warning(
        #             f"股票 {stock_symbol} 在指定日期范围内没有数据，尝试向前查找"
        #         )
        #         # 向前查找一天的数据
        #         previous_date = datetime.strptime(start_date, "%Y-%m-%d") - timedelta(
        #             days=1
        #         )
        #         previous_date_str = DateUtils.format_date(previous_date)

        #         previous_data = self.db_manager.get_analysis_data(
        #             [stock_symbol],
        #             previous_date_str,
        #             end_date,
        #         )
        #         data.extend(previous_data)
        # 如果指定了博主，进行筛选
        if bloggers:
            data = [item for item in data if item["blogger_name"] in bloggers]
            logger.info(f"按博主筛选后剩余 {len(data)} 条数据")

        return data

    def _group_data_by_stock_and_blogger(
        self, raw_data: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Dict[str, List[str]]]]:
        """按股票代码和博主名称分组数据"""
        grouped_data = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

        for item in raw_data:
            stock_symbol = item["stock_symbol"]
            blogger_name = item["blogger_name"]

            # 将每个字段的值添加到对应的列表中
            for field in [
                "video_url",
                "video_date",
                "news_event",
                "news_event_date",
                "author_opinion",
                "author_prediction",
                "impact_timeframe",
            ]:
                grouped_data[stock_symbol][blogger_name][field].append(item[field])

        return dict(grouped_data)

    def _analyze_and_save_stock_with_retry(
        self,
        stock_symbol: str,
        stock_data: Dict[str, Dict[str, List[str]]],
        daily_date: str,
        max_retries: int = 3,
    ) -> bool:
        """分析股票并保存结果，带完整重试机制

        当任何环节失败时，都会从模型分析重新开始

        Returns:
            成功返回True，失败返回False
        """
        # 第零步：检查是否已存在分析结果
        # existing_results = self.db_manager.get_master_results(
        #     stock_symbol=stock_symbol, daily_date=daily_date
        # )
        # if existing_results:
        #     logger.info(
        #         f"股票 {stock_symbol} 在日期 {daily_date} 的分析结果已存在，跳过分析"
        #     )
        #     return True

        for attempt in range(max_retries):
            try:
                # 第一步：模型分析
                gemini_client = GeminiClient(self.config.gemini_model)
                analysis_result = gemini_client.analyze_master_data_with_retry_parsing(
                    stock_symbol, stock_data, daily_date
                )

                if not analysis_result:
                    raise ValueError("模型分析结果为空")

                # 第二步：验证并补全必需字段
                required_fields = [
                    "stock_symbol",
                    "total_score",
                    "score_dict",
                    "cluster_data",
                    "daily_date",
                    "meta_data",
                ]
                for field in required_fields:
                    if field not in analysis_result:
                        raise KeyError(f"分析结果缺少必需字段: {field}")

                # 第三步：准备入库数据
                result_data = {
                    "stock_symbol": analysis_result["stock_symbol"],
                    "total_score": analysis_result["total_score"],
                    "score_dict": json.dumps(
                        analysis_result["score_dict"], ensure_ascii=False
                    ),
                    "cluster_data": json.dumps(
                        analysis_result["cluster_data"], ensure_ascii=False
                    ),
                    "meta_data": json.dumps(
                        analysis_result["meta_data"], ensure_ascii=False
                    ),
                    "daily_date": analysis_result["daily_date"],
                }

                # 第四步：入库
                self.db_manager.insert_master_result(result_data)

                # 成功完成，打印摘要并返回
                logger.info(
                    f"股票 {stock_symbol} 分析完成，总分: {analysis_result['total_score']:.3f}"
                )
                self._print_analysis_summary(
                    stock_symbol, analysis_result, stock_data, daily_date
                )
                return True

            except Exception as e:
                logger.warning(
                    f"股票 {stock_symbol} 第 {attempt + 1} 次尝试失败: {str(e)}"
                )
                if attempt == max_retries - 1:
                    logger.error(
                        f"股票 {stock_symbol} 经过 {max_retries} 次重试仍然失败"
                    )
                    return False

        return False

    def _print_analysis_summary(
        self,
        stock_symbol: str,
        analysis_result: Dict[str, Any],
        stock_data: Dict[str, Dict[str, List[str]]],
        daily_date: str,
    ):
        """打印分析结果摘要"""
        print(f"\n{'='*60}")
        print(f"股票分析结果 - {stock_symbol}")
        print(f"{'='*60}")
        print(f"分析日期: {daily_date}")
        print(f"总体评分: {analysis_result['total_score']:.3f}")
        print(
            f"博主评分: {json.dumps(analysis_result['score_dict'], ensure_ascii=False, indent=2)}"
        )
        print(f"参与博主数量: {len(analysis_result['cluster_data'])}")
        print(
            f"原始数据条数: {sum(len(blogger_data['author_prediction']) for blogger_data in stock_data.values())}"
        )
        print(f"{'='*60}")

    def run_daily_analysis(self) -> bool:
        """每日自动分析"""
        return self.run(mode="daily")

    def run_custom_analysis(
        self, stock_symbols: List[str] = None, bloggers: List[str] = None
    ) -> bool:
        """自定义分析"""
        return self.run(mode="custom", stock_symbols=stock_symbols, bloggers=bloggers)

    def _analyze_stocks_parallel(
        self,
        grouped_data: Dict[str, Dict[str, Dict[str, List[str]]]],
        daily_date: str,
        max_workers: int = 9,
    ) -> int:
        """并行分析多个股票，使用带重试的完整流程

        Args:
            grouped_data: 按股票分组的数据
            daily_date: 分析日期
            max_workers: 最大线程数

        Returns:
            成功分析的股票数量
        """
        total_stocks = len(grouped_data)
        logger.info(f"开始并行分析 {total_stocks} 个股票，使用 {max_workers} 个线程")

        success_count = 0

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 提交所有任务
            future_to_stock = {
                executor.submit(
                    self._analyze_and_save_stock_with_retry,
                    stock_symbol,
                    stock_data,
                    daily_date,
                ): stock_symbol
                for stock_symbol, stock_data in grouped_data.items()
            }

            # 收集所有结果
            for future in as_completed(future_to_stock):
                stock_symbol = future_to_stock[future]
                try:
                    if future.result():
                        success_count += 1
                        logger.info(f"股票 {stock_symbol} 处理成功")
                    else:
                        logger.error(f"股票 {stock_symbol} 处理失败")
                except Exception as e:
                    logger.error(f"股票 {stock_symbol} 处理异常: {str(e)}")

        logger.info(f"分析完成: {success_count}/{total_stocks} 个股票成功处理")
        return success_count


if __name__ == "__main__":
    # 示例用法
    config = Config()
    analyzer = MasterAnalyzer(config)

    if analyzer.run_daily_analysis():
        print("每日分析运行成功")
    else:
        print("每日分析运行失败")

    # 如果需要自定义分析，可以调用 run_custom_analysis 方法
    # analyzer.run_custom_analysis(stock_symbols=['AAPL', 'GOOGL'], bloggers=['某博主'])
