"""
飞书机器人推送服务 - 最终优化整合版
"""

import json
import requests
import os
from typing import Dict, List, Any
from datetime import datetime
from logging import getLogger, StreamHandler, Formatter, INFO


# --- 日志配置 ---
def setup_logger(name):
    logger = getLogger(name)
    logger.setLevel(INFO)
    if not logger.handlers:
        handler = StreamHandler()
        formatter = Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


logger = setup_logger(__name__)


class FeishuNotifier:
    """飞书机器人通知服务基类"""

    def __init__(self, webhook_url: str):
        if not webhook_url:
            raise ValueError("飞书 Webhook URL 不能为空")
        self.webhook_url = webhook_url

    def send_message(self, payload: Dict[str, Any]) -> bool:
        try:
            headers = {"Content-Type": "application/json"}
            response = requests.post(
                self.webhook_url, json=payload, headers=headers, timeout=30
            )
            response.raise_for_status()
            result = response.json()
            if result.get("code") == 0 or result.get("StatusCode") == 0:
                logger.info("飞书消息发送成功")
                return True
            else:
                logger.error(f"飞书消息发送失败: {result.get('msg', '未知错误')}")
                return False
        except requests.exceptions.RequestException as e:
            logger.error(f"发送飞书消息时发生HTTP请求错误: {e}")
            return False
        except Exception as e:
            logger.error(f"发送飞书消息时发生未知错误: {e}")
            return False


class FeishuCardNotifier(FeishuNotifier):
    """飞书卡片消息通知器 - 发送内容丰富的交互式卡片报告"""

    def send_analysis_card(self, results: List[Dict[str, Any]]) -> bool:
        if not results:
            logger.warning("没有分析结果可发送")
            return False

        analysis_date = results[0].get(
            "daily_date", datetime.now().strftime("%Y-%m-%d")
        )

        card_title = f"YouTube 分析日报 ({analysis_date})"

        markdown_content = self._generate_complete_markdown(results)

        card_payload = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "template": "blue",
                    "title": {"tag": "plain_text", "content": card_title},
                },
                "elements": [{"tag": "markdown", "content": markdown_content}],
            },
        }
        return self.send_message(card_payload)

    def _generate_complete_markdown(self, results: List[Dict[str, Any]]) -> str:
        sorted_results = sorted(results, key=lambda x: x["total_score"], reverse=True)
        lines = []

        # --- 恢复为带颜色和表情的序列格式 ---
        lines.append("📊 **总分汇总**")
        lines.append("")
        for i, result in enumerate(sorted_results, 1):
            stock = result["stock_symbol"]
            score = result["total_score"]
            emoji = self._get_score_emoji(score)
            score_color = self._get_score_color(score)
            # 恢复为最初的序列格式，不再尝试对齐
            lines.append(
                f"**{i}. {stock}** <font color='{score_color}'>{emoji} {score:.2f}</font>"
            )

        lines.append("")
        lines.append("ℹ️ **说明**: 🚀超级看涨 📈看涨 ⚖️中立 📉看跌 💥超级看跌")
        lines.append("")

        lines.append("---")
        lines.append("🔍 **Master Analysis 结果详情**")
        lines.append("")
        for result in sorted_results:
            lines.extend(self._generate_stock_detail_markdown(result))

        # --- 根据要求，保留底部的运行环境信息 ---
        env = os.getenv("project_env", "dev")
        lines.append("---")
        lines.append(f"<font color='grey'>**运行环境**: {env} </font>")

        return "\n".join(lines)

    def _generate_stock_detail_markdown(self, result: Dict[str, Any]) -> List[str]:
        lines = []
        stock_symbol = result["stock_symbol"]
        score = result["total_score"]
        emoji = self._get_score_emoji(score)
        rating = self._get_score_rating(score)
        score_color = self._get_score_color(score)
        daily_date = result.get("daily_date", "未知")

        lines.append(f"📊 **股票: {stock_symbol} | 日期: {daily_date}**")
        lines.append(
            f"**总体评分**: <font color='{score_color}'>{emoji} {score:.3f} ({rating})</font>"
        )
        lines.append("")

        try:
            score_dict = json.loads(result["score_dict"])
            cluster_data = json.loads(result["cluster_data"])
            sorted_bloggers = sorted(
                score_dict.items(), key=lambda x: x[1], reverse=True
            )

            if sorted_bloggers:
                lines.append("**博主评分详情**:")
                for blogger, blogger_score in sorted_bloggers:
                    clean_blogger_name = blogger.lstrip("@")
                    blogger_emoji = self._get_score_emoji(blogger_score)
                    blogger_rating = self._get_score_rating(blogger_score)
                    blogger_color = self._get_score_color(blogger_score)
                    lines.append(
                        f"  • **@{clean_blogger_name}**: <font color='{blogger_color}'>{blogger_emoji} {blogger_score:.3f} ({blogger_rating})</font>"
                    )
                lines.append("")

                lines.append("**博主观点摘要**:")
                for blogger, blogger_score in sorted_bloggers:
                    clean_blogger_name = blogger.lstrip("@")
                    blogger_emoji = self._get_score_emoji(blogger_score)
                    blogger_rating = self._get_score_rating(blogger_score)
                    blogger_color = self._get_score_color(blogger_score)

                    lines.append(
                        f"  📝 **@{clean_blogger_name}**: <font color='{blogger_color}'>{blogger_emoji} {blogger_score:.3f} ({blogger_rating})</font>"
                    )

                    if blogger in cluster_data:
                        blogger_data = cluster_data[blogger]
                        news_event = blogger_data.get("news_event", "").strip()
                        if news_event:
                            lines.append(f"    **新闻事件**: {news_event}")

                        opinion_text = blogger_data.get("author_opinion", "").strip()
                        if opinion_text:
                            lines.append(f"    **观点总结**: {opinion_text}")

                        impact_time = blogger_data.get("impact_timeframe", "").strip()
                        if impact_time:
                            lines.append(f"    **影响时间**: {impact_time}")

                    lines.append("")

        except (json.JSONDecodeError, TypeError, KeyError) as e:
            logger.warning(f"解析 {stock_symbol} 详细数据失败: {e}")
            lines.append("> *详细数据解析失败*")
            lines.append("")

        analysis_time = result.get("created_at", "")
        if analysis_time:
            lines.append(f"**分析时间**: {analysis_time}")

        lines.append("------------------------------------------------------------")
        lines.append("")

        return lines

    def _get_score_emoji(self, score: float) -> str:
        if score >= 0.8:
            return "🚀"
        if score >= 0.3:
            return "📈"
        if score >= -0.2:
            return "⚖️"
        if score >= -0.7:
            return "📉"
        return "💥"

    def _get_score_rating(self, score: float) -> str:
        if score >= 0.8:
            return "超级看涨"
        if score >= 0.3:
            return "看涨"
        if score >= -0.2:
            return "中立"
        if score >= -0.7:
            return "看跌"
        return "超级看跌"

    def _get_score_color(self, score: float) -> str:
        if score >= 0.3:
            return "green"
        if score >= -0.2:
            return "orange"
        return "red"


class FeishuService:
    """飞书服务统一入口"""

    def __init__(self, webhook_url: str):
        self.card_notifier = FeishuCardNotifier(webhook_url)

    def send_analysis_card(self, results: List[Dict[str, Any]]) -> bool:
        return self.card_notifier.send_analysis_card(results)


# --- 使用示例 ---
if __name__ == "__main__":
    webhook_url = os.getenv("FEISHU_WEBHOOK_URL")
    if not webhook_url:
        print("错误：请先设置环境变量 FEISHU_WEBHOOK_URL")
    else:
        mock_results = [
            {
                "daily_date": "2025-07-24",
                "stock_symbol": "META",
                "total_score": 0.95,
                "score_dict": "{}",
                "cluster_data": "{}",
                "created_at": "2025-07-24 07:34:00",
            },
            {
                "daily_date": "2025-07-24",
                "stock_symbol": "AAPL",
                "total_score": 0.63,
                "score_dict": "{}",
                "cluster_data": "{}",
                "created_at": "2025-07-24 07:34:00",
            },
            {
                "daily_date": "2025-07-24",
                "stock_symbol": "GOOGL",
                "total_score": 0.49,
                "score_dict": "{}",
                "cluster_data": "{}",
                "created_at": "2025-07-24 07:34:00",
            },
            {
                "daily_date": "2025-07-24",
                "stock_symbol": "QQQ",
                "total_score": 0.33,
                "score_dict": "{}",
                "cluster_data": "{}",
                "created_at": "2025-07-24 07:34:00",
            },
            {
                "daily_date": "2025-07-24",
                "stock_symbol": "TSLA",
                "total_score": 0.02,
                "score_dict": "{}",
                "cluster_data": "{}",
                "created_at": "2025-07-24 07:34:00",
            },
        ]
        feishu_service = FeishuService(webhook_url)
        success = feishu_service.send_analysis_card(mock_results)
        if success:
            print("✅ 最终优化整合版分析报告卡片已成功发送！")
        else:
            print("❌ 分析报告卡片发送失败，请检查日志。")
