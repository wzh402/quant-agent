"""
结果查询类 - 专业的分析结果查询和输出
"""

import os
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from core.database import DatabaseManager
from utils.date_utils import DateUtils
from utils.logger_config import setup_logger

logger = setup_logger(__name__)


class ResultsQuery:
    """结果查询类，提供专业的分析结果查询和输出功能"""

    def __init__(self):
        self.db_manager = DatabaseManager()
        self.results_dir = "results"
        self._ensure_results_directory()

    def _ensure_results_directory(self):
        """确保结果目录存在"""
        os.makedirs(self.results_dir, exist_ok=True)

    def _format_score(self, score: float) -> str:
        """格式化分数为带描述的字符串"""
        if score >= 0.8:
            return f"🚀 {score:.3f} (超级看涨)"
        elif score >= 0.3:
            return f"📈 {score:.3f} (看涨)"
        elif score >= -0.2:
            return f"⚖️ {score:.3f} (中立)"
        elif score >= -0.7:
            return f"📉 {score:.3f} (看跌)"
        else:
            return f"💥 {score:.3f} (超级看跌)"

    def _format_score_short(self, score: float) -> str:
        """格式化分数为简短版本"""
        if score >= 0.8:
            return f"🚀{score:.2f}"
        elif score >= 0.3:
            return f"📈{score:.2f}"
        elif score >= -0.2:
            return f"⚖️{score:.2f}"
        elif score >= -0.7:
            return f"📉{score:.2f}"
        else:
            return f"💥{score:.2f}"

    def query_results(
        self,
        stock_symbol: Optional[str] = None,
        daily_date: Optional[str] = None,
        show_details: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        查询分析结果

        Args:
            stock_symbol: 股票代码（可选）
            daily_date: 日期（可选，默认当日）
            show_details: 是否显示详细信息
        """
        # 如果没有指定日期，使用当日日期
        if not daily_date:
            daily_date = DateUtils.format_date(DateUtils.get_current_eastern_time())

        results = self.db_manager.get_master_results(stock_symbol, daily_date)

        if not results:
            logger.info("没有找到符合条件的结果")
            return []

        # 显示结果
        self._display_results(results, show_details)

        return results

    def _display_results(self, results: List[Dict[str, Any]], show_details: bool):
        """显示查询结果"""
        # 生成完整的格式化输出
        output = self._generate_formatted_output(results, show_details)
        print(output)

    def _generate_formatted_output(
        self, results: List[Dict[str, Any]], show_details: bool = True
    ) -> str:
        """生成统一的格式化输出"""
        output_lines = []

        # 添加汇总表格
        output_lines.extend(self._generate_summary_table(results))

        if show_details:
            output_lines.append("")
            output_lines.append("=" * 60)
            output_lines.append("Master Analysis 结果详情")
            output_lines.append("=" * 60)

            for result in results:
                output_lines.extend(self._generate_detailed_result(result))

        return "\n".join(output_lines)

    def _generate_summary_table(self, results: List[Dict[str, Any]]) -> List[str]:
        """生成汇总表格"""
        lines = []

        lines.append("=" * 60)
        lines.append("📊 总分汇总表格")
        lines.append("=" * 60)

        if not results:
            lines.append("没有数据可显示")
            return lines

        # 按总分排序（从高到低）
        sorted_results = sorted(results, key=lambda x: x["total_score"], reverse=True)

        # 计算列宽，确保对齐美观
        stock_width = max(
            len("股票"), max(len(result["stock_symbol"]) for result in sorted_results)
        )
        date_width = max(len("日期"), len("2025-06-06"))
        score_width = max(len("总分"), 13)

        # 表头
        header = f"{'股票':<{stock_width}} │ {'日期':<{date_width}} │ {'总分':<{score_width}}"
        lines.append(header)

        # 分隔线
        separator = "─" * stock_width + "┼" + "─" * date_width + "┼" + "─" * score_width
        lines.append(separator)

        # 数据行
        for result in sorted_results:
            total_score_formatted = self._format_score_short(result["total_score"])
            row = f"{result['stock_symbol']:<{stock_width}} │ {result['daily_date']:<{date_width}} │ {total_score_formatted:<{score_width}}"
            lines.append(row)

        lines.append("─" * len(header))
        lines.append("📝 说明: 🚀超级看涨 📈看涨 ⚖️中立 📉看跌 💥超级看跌")

        return lines

    def _generate_detailed_result(self, result: Dict[str, Any]) -> List[str]:
        """生成详细结果"""
        lines = []

        lines.append("")
        lines.append(
            f"📊 股票: {result['stock_symbol']} | 日期: {result['daily_date']}"
        )
        lines.append(f"总体评分: {self._format_score(result['total_score'])}")

        try:
            score_dict = json.loads(result["score_dict"])
            cluster_data = json.loads(result["cluster_data"])

            lines.append("")
            lines.append("博主评分详情:")
            # 按评分排序显示博主
            sorted_bloggers = sorted(
                score_dict.items(), key=lambda x: x[1], reverse=True
            )
            for blogger, score in sorted_bloggers:
                lines.append(f"  • {blogger}: {self._format_score(score)}")

            lines.append("")
            lines.append("博主观点摘要:")
            # 按相同顺序显示观点摘要
            for blogger, score in sorted_bloggers:
                if blogger in cluster_data:
                    data = cluster_data[blogger]
                    lines.append(f"  📝 {blogger}: {self._format_score(score)}")
                    lines.append(f"    新闻事件: {data['news_event']}")
                    lines.append(f"    观点总结: {data['author_opinion']}")
                    lines.append(f"    影响时间: {data['impact_timeframe']}")
                    lines.append("")

        except json.JSONDecodeError as e:
            logger.error(f"解析详细数据时出错: {e}")
            lines.append(f"解析详细数据时出错: {e}")

        lines.append(f"分析时间: {result['created_at']}")
        lines.append("-" * 60)

        return lines

    def export_to_file(
        self, daily_date: Optional[str] = None, stock_symbol: Optional[str] = None
    ) -> str:
        """
        导出结果到txt文件

        Args:
            daily_date: 日期（可选，默认当日）
            stock_symbol: 股票代码（可选）

        Returns:
            导出文件的路径
        """
        # 如果没有指定日期，使用当日日期
        if not daily_date:
            daily_date = DateUtils.format_date(DateUtils.get_current_eastern_time())

        results = self.db_manager.get_master_results(stock_symbol, daily_date)

        if not results:
            logger.warning("没有找到符合条件的结果")
            return ""

        # 生成文件名
        filename_suffix = f"_{stock_symbol}" if stock_symbol else ""
        filename = f"result_{daily_date}{filename_suffix}.txt"
        filepath = os.path.join(self.results_dir, filename)

        # 生成统一格式的输出内容
        content = self._generate_formatted_output(results, show_details=True)

        # 写入文件
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"结果已导出到文件: {filepath}")
        return filepath

    def run(
        self,
        stock_symbol: Optional[str] = None,
        daily_date: Optional[str] = None,
        show_details: bool = True,
        export_file: bool = True,
    ) -> bool:
        """
        运行结果查询

        Args:
            stock_symbol: 股票代码（可选）
            daily_date: 日期（可选，默认当日）
            show_details: 是否显示详细信息
            export_file: 是否导出文件
        """
        try:
            # 查询并显示结果
            results = self.query_results(stock_symbol, daily_date, show_details)

            if not results:
                return False

            # 导出文件
            if export_file:
                self.export_to_file(daily_date, stock_symbol)

            return True

        except Exception as e:
            logger.error(f"查询结果时发生错误: {e}")
            return False
