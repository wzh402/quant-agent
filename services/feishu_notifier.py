"""
飞书机器人推送服务 - 最终优化整合版
"""

import json
import requests
import os
import time
from typing import Dict, List, Any, Optional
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


class FeishuAppNotifier:
    """飞书企业应用通知器 - 通过企业应用发送文件消息"""

    def __init__(self, app_id: str, app_secret: str, receive_id: str):
        if not all([app_id, app_secret, receive_id]):
            raise ValueError("飞书企业应用 App ID、App Secret 和 Receive ID 不能为空")
        self.app_id = app_id
        self.app_secret = app_secret
        self.receive_id = receive_id
        self.base_url = "https://open.feishu.cn"
        self._access_token = None
        self._token_expires_at = 0

    def _get_tenant_access_token(self) -> Optional[str]:
        """获取 tenant_access_token"""
        current_time = int(time.time())
        if self._access_token and current_time < self._token_expires_at:
            return self._access_token

        url = f"{self.base_url}/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}
        headers = {"Content-Type": "application/json"}

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()

            if result.get("code") == 0:
                self._access_token = result["tenant_access_token"]
                self._token_expires_at = current_time + result.get("expire", 7200) - 300
                logger.info("获取飞书企业应用访问令牌成功")
                return self._access_token
            else:
                logger.error(
                    f"获取飞书企业应用访问令牌失败: {result.get('msg', '未知错误')}"
                )
                return None

        except requests.exceptions.RequestException as e:
            logger.error(f"获取飞书企业应用访问令牌时发生HTTP请求错误: {e}")
            return None
        except Exception as e:
            logger.error(f"获取飞书企业应用访问令牌时发生未知错误: {e}")
            return None

    def _upload_file(self, file_path: str) -> Optional[str]:
        """上传文件并获取 file_key"""
        access_token = self._get_tenant_access_token()
        if not access_token:
            return None

        url = f"{self.base_url}/open-apis/im/v1/files"
        headers = {"Authorization": f"Bearer {access_token}"}

        try:
            # 获取原始文件名
            original_filename = os.path.basename(file_path)

            with open(file_path, "rb") as file_content:
                # 根据飞书官方文档，使用正确的表单数据格式
                # 确保文件名保持原始名称
                files = {"file": (original_filename, file_content, "text/plain")}
                data = {
                    "file_type": "stream",
                    "file_name": original_filename,  # 显式指定文件名
                }

                response = requests.post(
                    url, headers=headers, files=files, data=data, timeout=60
                )

                # 获取详细的错误信息
                try:
                    result = response.json()
                    logger.info(f"上传文件响应: {result}")
                except:
                    logger.info(
                        f"上传文件响应状态码: {response.status_code}, 内容: {response.text}"
                    )

                response.raise_for_status()

                if result.get("code") == 0:
                    file_key = result["data"]["file_key"]
                    logger.info(f"文件上传成功，file_key: {file_key}")
                    return file_key
                else:
                    logger.error(f"文件上传失败: {result.get('msg', '未知错误')}")
                    return None

        except FileNotFoundError:
            logger.error(f"文件不存在: {file_path}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"上传文件时发生HTTP请求错误: {e}")
            return None
        except Exception as e:
            logger.error(f"上传文件时发生未知错误: {e}")
            return None

    def send_file_message(
        self, file_path: str, summary_results: List[Dict[str, Any]] = None
    ) -> bool:
        """发送文件消息，可选择包含汇总结果"""
        # 首先上传文件
        file_key = self._upload_file(file_path)
        if not file_key:
            return False

        # 获取访问令牌
        access_token = self._get_tenant_access_token()
        if not access_token:
            return False

        # 发送消息
        url = f"{self.base_url}/open-apis/im/v1/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        # 如果提供了汇总结果，先发送汇总文本
        if summary_results:
            summary_text = self._generate_summary_text(summary_results, file_path)
            text_payload = {
                "receive_id": self.receive_id,
                "msg_type": "text",
                "content": json.dumps({"text": summary_text}),
            }
            try:
                params = {"receive_id_type": "chat_id"}
                text_response = requests.post(
                    url, params=params, json=text_payload, headers=headers, timeout=30
                )
                text_response.raise_for_status()
                text_result = text_response.json()
                if text_result.get("code") != 0:
                    logger.warning(
                        f"发送汇总文本失败: {text_result.get('msg', '未知错误')}"
                    )
            except Exception as e:
                logger.warning(f"发送汇总文本时发生错误: {e}")

        # 发送文件消息
        content = {"file_key": file_key}
        file_payload = {
            "receive_id": self.receive_id,
            "msg_type": "file",
            "content": json.dumps(content),
        }

        try:
            params = {"receive_id_type": "chat_id"}
            response = requests.post(
                url, params=params, json=file_payload, headers=headers, timeout=30
            )
            response.raise_for_status()
            result = response.json()

            if result.get("code") == 0:
                logger.info("飞书文件消息发送成功")
                return True
            else:
                logger.error(f"飞书文件消息发送失败: {result.get('msg', '未知错误')}")
                return False

        except requests.exceptions.RequestException as e:
            logger.error(f"发送飞书文件消息时发生HTTP请求错误: {e}")
            return False
        except Exception as e:
            logger.error(f"发送飞书文件消息时发生未知错误: {e}")
            return False

    def _generate_summary_text(
        self, results: List[Dict[str, Any]], file_path: str
    ) -> str:
        """生成精简的汇总文本"""
        if not results:
            return "📊 分析报告"

        # 获取日期和文件信息
        analysis_date = results[0].get(
            "daily_date", datetime.now().strftime("%Y-%m-%d")
        )
        file_size = (
            round(os.path.getsize(file_path) / (1024 * 1024), 2)
            if os.path.exists(file_path)
            else 0
        )

        # 排序结果
        sorted_results = sorted(results, key=lambda x: x["total_score"], reverse=True)

        lines = []
        lines.append(f"📈 股票分析日报 | {analysis_date}")
        lines.append("")

        # 生成简洁的评分表格
        for i, result in enumerate(sorted_results, 1):
            stock = result["stock_symbol"]
            score = result["total_score"]
            emoji = self._get_score_emoji(score)

            # 简化评分显示
            lines.append(f"{i}. {stock} {emoji} {score:.2f}")

        lines.append("")
        lines.append(f"📄 详细报告 ({file_size}MB)")

        return "\n".join(lines)

    def _get_score_emoji(self, score: float) -> str:
        """获取评分对应的emoji"""
        if score >= 0.8:
            return "🚀"
        if score >= 0.3:
            return "📈"
        if score >= -0.2:
            return "⚖️"
        if score >= -0.7:
            return "📉"
        return "💥"


class FeishuService:
    """飞书服务统一入口"""

    def __init__(
        self,
        webhook_url: str = None,
        app_id: str = None,
        app_secret: str = None,
        receive_id: str = None,
    ):
        # 卡片通知器（使用自定义机器人）
        if webhook_url:
            self.card_notifier = FeishuCardNotifier(webhook_url)
        else:
            self.card_notifier = None

        # 文件通知器（使用企业应用）
        if all([app_id, app_secret, receive_id]):
            self.app_notifier = FeishuAppNotifier(app_id, app_secret, receive_id)
        else:
            self.app_notifier = None

    def send_analysis_card(self, results: List[Dict[str, Any]]) -> bool:
        """发送分析卡片（使用自定义机器人）"""
        if not self.card_notifier:
            logger.error("未配置飞书自定义机器人，无法发送卡片")
            return False
        return self.card_notifier.send_analysis_card(results)

    def send_analysis_file(
        self, file_path: str, results: List[Dict[str, Any]] = None
    ) -> bool:
        """发送分析文件（使用企业应用）"""
        if not self.app_notifier:
            logger.error("未配置飞书企业应用，无法发送文件")
            return False
        return self.app_notifier.send_file_message(file_path, results)

    def send_complete_report(
        self, results: List[Dict[str, Any]], file_path: str = None
    ) -> bool:
        """发送完整报告（卡片+文件）"""
        success_count = 0

        # 发送卡片
        if self.card_notifier and results:
            if self.send_analysis_card(results):
                success_count += 1
                logger.info("飞书卡片发送成功")
            else:
                logger.warning("飞书卡片发送失败")

        # 发送文件
        if self.app_notifier and file_path and os.path.exists(file_path):
            if self.send_analysis_file(file_path, results):
                success_count += 1
                logger.info("飞书文件发送成功")
            else:
                logger.warning("飞书文件发送失败")

        return success_count > 0


# --- 使用示例 ---
if __name__ == "__main__":
    # 卡片消息测试
    webhook_url = os.getenv("FEISHU_WEBHOOK_URL")

    # 企业应用测试
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")
    receive_id = os.getenv("FEISHU_RECEIVE_ID")

    if not webhook_url and not all([app_id, app_secret, receive_id]):
        print("错误：请先设置飞书相关环境变量")
        print("需要设置:")
        print("- FEISHU_WEBHOOK_URL (用于卡片消息)")
        print("- FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_RECEIVE_ID (用于文件消息)")
    else:
        mock_results = [
            {
                "daily_date": "2025-08-04",
                "stock_symbol": "META",
                "total_score": 0.95,
                "score_dict": '{"@NaNaShuoMeiGu": 0.9, "@SUNNYFINANCE": 0.8}',
                "cluster_data": '{"@NaNaShuoMeiGu": {"news_event": "META财报超预期", "author_opinion": "强烈看好", "impact_timeframe": "短期"}}',
                "created_at": "2025-08-04 07:34:00",
            },
            {
                "daily_date": "2025-08-04",
                "stock_symbol": "AAPL",
                "total_score": 0.63,
                "score_dict": '{"@David_analyze_stock": 0.7, "@RhinoFinance": 0.5}',
                "cluster_data": '{"@David_analyze_stock": {"news_event": "苹果新产品发布", "author_opinion": "持续看好", "impact_timeframe": "中期"}}',
                "created_at": "2025-08-04 07:34:00",
            },
            {
                "daily_date": "2025-08-04",
                "stock_symbol": "TSLA",
                "total_score": 0.02,
                "score_dict": '{"@TradesMax": 0.1, "@老李玩钱": -0.1}',
                "cluster_data": '{"@TradesMax": {"news_event": "特斯拉交付数据", "author_opinion": "谨慎观望", "impact_timeframe": "短期"}}',
                "created_at": "2025-08-04 07:34:00",
            },
        ]

        # 创建统一服务
        feishu_service = FeishuService(
            webhook_url=webhook_url,
            app_id=app_id,
            app_secret=app_secret,
            receive_id=receive_id,
        )

        print("🚀 开始测试飞书通知功能...")

        # 测试卡片发送
        if webhook_url:
            print("\n📊 测试卡片消息...")
            if feishu_service.send_analysis_card(mock_results):
                print("✅ 卡片消息发送成功！")
            else:
                print("❌ 卡片消息发送失败")

        # 测试文件发送（需要先创建一个测试文件）
        if all([app_id, app_secret, receive_id]):
            print("\n📁 测试文件消息...")
            # 创建测试文件
            test_file_path = "/tmp/test_analysis_report.txt"
            with open(test_file_path, "w", encoding="utf-8") as f:
                f.write("这是一个测试分析报告文件\n")
                f.write("股票: META, AAPL, TSLA\n")
                f.write("分析时间: 2025-08-04\n")
                f.write("详细内容...\n")

            if feishu_service.send_analysis_file(test_file_path, mock_results):
                print("✅ 文件消息发送成功！")
                # 清理测试文件
                os.remove(test_file_path)
            else:
                print("❌ 文件消息发送失败")
                # 清理测试文件
                if os.path.exists(test_file_path):
                    os.remove(test_file_path)

        print("\n🎉 测试完成！")
