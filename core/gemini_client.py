"""
Gemini分析客户端 - 管理视频内容分析
"""

import json
import re
from typing import Optional, List, Dict, Any
from google import genai
from google.genai import types
from utils.logger_config import setup_logger
from utils.retry_utils import retry_with_exponential_backoff, retry_with_smart_backoff

logger = setup_logger(__name__)


class GeminiClient:
    """Gemini分析客户端"""

    def __init__(self, model_name: str = "gemini-2.5-flash-preview-05-20"):
        self.model_name = model_name
        self.client = None
        self._initialize_client()

    @staticmethod
    def _is_token_limit_error(exception: Exception) -> bool:
        """检查是否为token限制错误"""
        error_str = str(exception)
        return (
            "token count" in error_str
            and "exceeds" in error_str
            and "maximum number of tokens allowed" in error_str
        )

    def _initialize_client(self) -> bool:
        """初始化Gemini客户端"""
        try:
            self.client = genai.Client()
            logger.info("Gemini客户端初始化成功")
            return True
        except Exception as e:
            logger.error(f"Gemini客户端初始化失败: {e}")
            return False

    def _create_analysis_prompt(
        self, video_url: str, blogger_name: str, published_at: str
    ) -> str:
        """创建视频分析提示词"""
        return f"""
作为一个专业的美国股市分析师，请根据提供的视频内容进行深度分析。你的任务是提取关键信息以及视频作者对于美股的趋势判断，总结成作者对每一个新闻事件和股票组合的预测条目，并严格按照指定的JSON格式输出，具体要求如下：

## 视频基本信息（上下文）：
- 视频链接: {video_url}
- 博主名字: {blogger_name}
- 视频发布日期: {published_at}

## 分析要求：

1. **新闻事件提取**：
   * 准确提取视频中作者提及的每一条**客观的**新闻事件。
   * 识别每条新闻事件的发生日期。如果视频中有明确日期，请使用`YYYY-MM-DD`格式；如果没有明确日期，请使用`"none"`。
   * **严格排除**：视频中的广告、与美股无关的闲聊、股票工具推广信息等。

2. **作者观点提取**：
   * 针对提取出的每一条新闻事件（或作者提到的事件），清晰识别并列出作者对此表达的所有**重要观点和结论**。

3. **涉及美股提取**：
   * 重点分析在作者的每个观点中明确提到的美股股票。
   * 请使用**标准的美股股票代码**（例如：苹果公司用 AAPL，谷歌公司用 GOOGL）。如果观点是针对美股大盘整体或者标普500指数等与SPY相关的，请填`SPY`；如果是对于纳斯达克100指数或者科技类等与QQQ相关的，请使用`QQQ`。
   * 如果作者没有提及具体的美股股票代码并且与美股市场无关，请填`"none"`。
   * 为每个事件和股票的组合分别创建一个条目，如果一个新闻事件关联到多个股票，则为每个股票创建一个独立的条目，例如一条新闻事件关联到 AAPL 和 SPY，则需要创建两个条目。

4. **股票趋势预测**：
   * 基于作者的观点和分析，判断每个条目中作者对所提及的每个股票**未来**趋势的**情绪或明确预测**。请从以下五个类别中选择一个：[`超级看涨`、`看涨`、`中立`、`看跌`、`超级看跌`]。
   * 必须根据作者的明确预测或者观点内容进行合理推断，确保股票预测的类别与作者观点一致。

5. **影响范围**：
   * 分析作者对于每个新闻事件及相关股票预测的可能受影响的时间范围。请从以下三个类别中选择一个：[`未来1～3天`、`未来一周`、`未来一个月及以上`]。
   * 如果作者没有明确提及时间范围，请根据其观点内容进行合理推断。

6. **输出语言**：
   * 所有输出字段的内容都必须是**中文**。如果原始信息是英文或其他语言，请翻译成中文。

## 输出格式要求：

你的输出**必须**是一个完整的JSON数组。数组中的每个元素都是一个JSON对象，代表视频中一个独立的"新闻事件"与一个"关联股票"的组合条目分析。

* 如果一个新闻事件关联到多个股票，则应为每个股票分别创建一个JSON对象。
* 每个JSON对象的字段、结构和数据类型必须与下方定义完全一致。
* 整个输出**必须且只能**以 ```json 开头，并以 ``` 结尾，确保JSON代码块前后没有任何额外的字符、解释或注释，格式可以被正确解析。

```json
[
    {{
        "video_url": "{video_url}",
        "blogger_name": "{blogger_name}",
        "video_date": "{published_at}",
        "news_event": "（中文）新闻事件或现象的客观描述",
        "news_event_date": "（YYYY-MM-DD 或 none）新闻事件发生的日期",
        "author_opinion": "（中文）作者针对此事件/判断和相关股票的具体观点和结论",
        "stock_symbol": "（例如：AAPL 或 GOOGL 或 SPY 等）作者提到的美股标准股票代码",
        "author_prediction": "（中文）从五类中选择：超级看涨、看涨、中立、看跌、超级看跌",
        "impact_timeframe": "（中文）从三类中选择：未来1～3天、未来一周、未来一个月及以上"
    }},
    // 如果视频中还有其他新闻事件和股票的组合，请继续添加类似的JSON对象...
]
```

## 示例：
假设视频片段关键内容摘要如下：
"大家好，这里是[博主名字]。今天日期是[视频发布日期]。上周五（假设是2025年5月23日），美联储主席鲍威尔发表了关于通胀的讲话，暗示了未来可能放缓加息步伐。我认为这对科技股是个好消息，特别是像苹果（AAPL）这样的成长型股票，短期内（未来一周）可能会有一波上涨，我对此持看涨态度。但对于整体市场（SPY），我认为影响可能比较中性，因为其他行业还面临不确定性。"

对应的期望JSON输出：
```json
[
    {{
        "video_url": "{video_url}",
        "blogger_name": "{blogger_name}",
        "video_date": "{published_at}",
        "news_event": "美联储主席鲍威尔发表关于通胀的讲话，暗示未来可能放缓加息步伐",
        "news_event_date": "2025-05-23",
        "author_opinion": "这对科技股是好消息，特别是像苹果这样的成长型股票，短期内可能会有一波上涨。",
        "stock_symbol": "AAPL",
        "author_prediction": "看涨",
        "impact_timeframe": "未来一周"
    }},
    {{
        "video_url": "{video_url}",
        "blogger_name": "{blogger_name}",
        "video_date": "{published_at}",
        "news_event": "美联储主席鲍威尔发表关于通胀的讲话，暗示未来可能放缓加息步伐",
        "news_event_date": "2025-05-23",
        "author_opinion": "对于整体市场，影响可能比较中性，因为其他行业还面临不确定性。",
        "stock_symbol": "SPY",
        "author_prediction": "中立",
        "impact_timeframe": "未来一周"
    }}
]
```
请注意：上述示例中的日期和具体内容需要根据实际视频进行调整。此示例旨在展示如何将一个事件和不同股票/市场的观点拆分成多个条目

**重要提醒**：
1. 提取的信息必须全面且客观准确，都是来自视频内容的客观信息
2. 输出的JSON必须是有效的，确保所有字段都符合要求

请开始分析。
"""

    @retry_with_smart_backoff(
        max_retries=3,
        base_delay=60,
        stop_on_conditions=[_is_token_limit_error.__func__],
    )
    def analyze_video(
        self, video_url: str, video_title: str, blogger_name: str, published_at: str
    ) -> Optional[str]:
        """分析视频内容"""
        if not self.client:
            logger.error("Gemini客户端未初始化")
            return None

        try:
            prompt_text = self._create_analysis_prompt(
                video_url, blogger_name, published_at
            )

            video_part = types.Part(file_data=types.FileData(file_uri=video_url))
            prompt_part = types.Part(text=prompt_text)

            logger.info(f"开始分析视频: {video_title}")

            response = self.client.models.generate_content(
                model=self.model_name,
                contents=types.Content(parts=[video_part, prompt_part]),
            )

            if response.candidates and response.candidates[0].content.parts:
                result = ""
                for part in response.candidates[0].content.parts:
                    result += part.text

                logger.info("视频分析完成")
                return result
            else:
                logger.warning("Gemini返回空响应")
                return None

        except Exception as e:
            logger.error(f"调用Gemini API时发生错误: {e}")
            raise

    def analyze_video_with_retry_parsing(
        self,
        video_url: str,
        video_title: str,
        blogger_name: str,
        published_at: str,
        max_parse_retries: int = 3,
    ) -> List[Dict[str, Any]]:
        """分析视频内容并解析结果，如果解析失败会重试"""
        for attempt in range(max_parse_retries):
            try:
                # 调用原始的analyze_video方法
                result_str = self.analyze_video(
                    video_url, video_title, blogger_name, published_at
                )
                if not result_str:
                    return []

                # 尝试解析结果
                parsed_results = self.parse_results(result_str)
                if parsed_results:  # 解析成功
                    if parsed_results == "empty":
                        logger.warning(f"视频 {video_title} 没有有效的分析结果")
                        return []
                    return parsed_results

                # 解析失败，如果不是最后一次尝试，则重试
                if attempt < max_parse_retries - 1:
                    logger.warning(
                        f"视频 {video_title} JSON解析失败，第 {attempt + 1} 次尝试，准备重新分析"
                    )
                else:
                    logger.error(
                        f"视频 {video_title} 在 {max_parse_retries} 次尝试后JSON解析仍然失败"
                    )
                    return []

            except Exception as e:
                # 如果是token限制错误或最后一次尝试，直接抛出异常
                if self._is_token_limit_error(e) or attempt == max_parse_retries - 1:
                    raise e
                logger.warning(
                    f"视频 {video_title} 分析失败，第 {attempt + 1} 次尝试: {e}"
                )

        return []

    def parse_results(self, result_str: str) -> List[Dict[str, Any]]:
        """
        精简地解析模型返回的JSON字符串。

        兼容直接的JSON数组 `[...]` 和包含 `{"results": [...]}` 的对象。
        """
        if not result_str:
            return "empty"

        # 优先从markdown代码块中提取内容，否则使用整个剥离首尾空白的字符串
        json_text = result_str.strip()
        if match := re.search(
            r"```(?:json)?\s*(\[[\s\S]*?\]|\{[\s\S]*?\})\s*```", json_text, re.DOTALL
        ):
            json_text = match.group(1).strip()

        try:
            data = json.loads(json_text)

            # 若data是字典,则取"results"的值;否则,假定data本身就是目标列表
            results = data.get("results") if isinstance(data, dict) else data

            # 验证最终结果是否为列表
            if isinstance(results, list):
                logger.info(f"成功解析JSON，提取 {len(results)} 条记录")
                if not results:
                    logger.warning("解析结果为空列表")
                    return "empty"
                return results

            logger.warning(f"期望得到列表，但解析结果类型为 {type(results).__name__}")
            return []

        except json.JSONDecodeError:
            logger.error(f"JSON解析失败，内容开头: {json_text[:200]}")
            return []
        except Exception as e:
            logger.error(f"处理结果时出现未知错误: {e}")
            return []

    def create_master_analysis_prompt(
        self,
        stock_symbol: str,
        stock_data: Dict[str, Dict[str, List[str]]],
        daily_date: str,
    ) -> str:
        """创建主分析提示词"""
        return f"""
作为一名专业的美国股市分析师，请基于多位博主对股票 {stock_symbol} 的观点进行综合分析，对同一个博主的观点进行聚合，并对不同博主的评分进行汇总，具体需求如下：

## 输入数据

股票代码: {stock_symbol}
分析日期: {daily_date}

博主观点数据:
{json.dumps(stock_data, ensure_ascii=False, indent=2)}

## 分析指导原则

1. **预测分数映射规则**:
   - 超级看涨: 0.8 到 1.0
   - 看涨: 0.3 到 0.7
   - 中立: -0.2 到 0.2
   - 看跌: -0.7 到 -0.3
   - 超级看跌: -1.0 到 -0.8

2. **每个博主的预测分数计算**:
   - 准确识别每条观点是否对该股票有效，去掉无关的观点
   - 综合考虑该博主所有观点的一致性和强度
   - 考虑新闻事件的重要性和时效性
   - 考虑影响时间范围的权重，越近的时间段权重越大
   - 最后计算出每个博主的预测分数，范围应在 -1.0 到 1.0 之间

3. **每个博主的观点聚类分析**:
   - 将每个博主的多条有效观点聚合为一个综合观点
   - 提取核心新闻事件和关键观点
   - 总结影响时间范围，如果博主多个观点时间范围不一致，请综合判断最主要的时间范围，从三类中选择：未来1～3天、未来一周、未来一个月及以上

4. **总分计算**:
   - 对所有博主分数进行加权平均
   - 输出范围应在 -1.0 到 1.0 之间

## 输出要求

请严格按照以下JSON格式输出分析结果。**必须使用```json代码块包围JSON内容**：

```json
{{
    "stock_symbol": "{stock_symbol}",
    "total_score": 0.0,
    "score_dict": {{
        "博主名称1": 0.0,
        "博主名称2": 0.0
    }},
    "cluster_data": {{
        "博主名称1": {{
            "prediction_score": 0.0,
            "news_event": "聚合后的新闻事件总结",
            "news_event_date": "事件日期总结或最重要的日期",
            "author_opinion": "该博主观点的综合总结",
            "impact_timeframe": "影响时间范围的总结"
        }},
        "博主名称2": {{
            "prediction_score": 0.0,
            "news_event": "聚合后的新闻事件总结",
            "news_event_date": "事件日期总结或最重要的日期", 
            "author_opinion": "该博主观点的综合总结",
            "impact_timeframe": "影响时间范围的总结"
        }}
    }},
    "meta_data": {json.dumps(stock_data, ensure_ascii=False, indent=8)},
    "daily_date": "{daily_date}"
}}
```

**重要提醒**:
1. 所有分数必须是浮点数，范围在 -1.0 到 1.0 之间
2. score_dict 中的分数必须与 cluster_data 中对应博主的 prediction_score 完全一致
3. 博主名称必须与输入数据中的完全一致
4. 必须包含所有输入数据中出现的博主
5. 仔细分析每个博主的所有观点，确保客观准确
5. 输出必须是有效的JSON格式，确保所有字段都符合要求

请开始分析并输出结果。
"""

    @retry_with_smart_backoff(
        max_retries=3,
        base_delay=20,
        stop_on_conditions=[_is_token_limit_error.__func__],
    )
    def analyze_master_data(
        self,
        stock_symbol: str,
        stock_data: Dict[str, Dict[str, List[str]]],
        daily_date: str,
    ) -> Optional[Dict[str, Any]]:
        """分析主数据"""
        if not self.client:
            logger.error("Gemini客户端未初始化")
            return None

        try:
            prompt = self.create_master_analysis_prompt(
                stock_symbol, stock_data, daily_date
            )

            logger.info(f"开始分析股票 {stock_symbol} 的主数据")

            response = self.client.models.generate_content(
                model=self.model_name, contents=prompt
            )

            if response.candidates and response.candidates[0].content.parts:
                result_text = ""
                for part in response.candidates[0].content.parts:
                    result_text += part.text

                # 解析JSON结果
                analysis_result = self._parse_master_result(result_text)
                if analysis_result:
                    logger.info(f"股票 {stock_symbol} 主分析完成")
                    return analysis_result
                else:
                    logger.error(f"股票 {stock_symbol} 主分析结果解析失败")
                    return None
            else:
                logger.warning(f"Gemini返回空响应 for {stock_symbol}")
                return None

        except Exception as e:
            logger.error(f"分析股票 {stock_symbol} 主数据时发生错误: {e}")
            raise

    def analyze_master_data_with_retry_parsing(
        self,
        stock_symbol: str,
        stock_data: Dict[str, Dict[str, List[str]]],
        daily_date: str,
        max_parse_retries: int = 3,
    ) -> Optional[Dict[str, Any]]:
        """分析主数据并解析结果，如果解析失败会重试"""
        for attempt in range(max_parse_retries):
            try:
                # 调用原始的analyze_master_data方法
                result = self.analyze_master_data(stock_symbol, stock_data, daily_date)
                if result:  # 解析成功
                    return result

                # 解析失败，如果不是最后一次尝试，则重试
                if attempt < max_parse_retries - 1:
                    logger.warning(
                        f"股票 {stock_symbol} 主分析JSON解析失败，第 {attempt + 1} 次尝试，准备重新分析"
                    )
                else:
                    logger.error(
                        f"股票 {stock_symbol} 在 {max_parse_retries} 次尝试后主分析JSON解析仍然失败"
                    )
                    return None

            except Exception as e:
                # 如果是token限制错误或最后一次尝试，直接抛出异常
                if self._is_token_limit_error(e) or attempt == max_parse_retries - 1:
                    raise e
                logger.warning(
                    f"股票 {stock_symbol} 主分析失败，第 {attempt + 1} 次尝试: {e}"
                )

        return None

    def _parse_master_result(self, response_text: str) -> Optional[Dict[str, Any]]:
        """解析主分析结果"""
        try:
            # 尝试从代码块中提取JSON
            match = re.search(
                r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", response_text, re.DOTALL
            )

            json_text = None
            if match:
                json_text = match.group(1)
            else:
                json_text = response_text.strip()
                if not json_text.startswith("{"):
                    logger.error(f"响应不是有效的JSON格式: {json_text[:100]}")
                    return None

            result = json.loads(json_text)
            logger.info("主分析JSON解析成功")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"主分析JSON解析错误: {e}")
            logger.error(f"解析失败的文本: {response_text[:500]}")
            return None
        except Exception as e:
            logger.error(f"主分析解析过程中发生错误: {e}")
            return None
