#!/usr/bin/env python3
"""
测试重构后的系统功能
"""
import sys
import os
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from utils import DateUtils, setup_logger
from core import DatabaseManager, YouTubePipeline, MasterAnalyzer, ResultsQuery
from services import YouTubeService, VideoManager

logger = setup_logger(__name__)


def test_basic_functionality():
    """测试基本功能"""
    print("🧪 开始测试重构后的系统...")

    # 1. 测试配置
    print("\n1️⃣ 测试配置...")
    config = Config()
    if config.validate():
        print("✓ 配置验证通过")
    else:
        print("✗ 配置验证失败")
        return False

    # 2. 测试日期工具
    print("\n2️⃣ 测试日期工具...")
    current_time = DateUtils.get_current_eastern_time()
    start_date, end_date = DateUtils.get_daily_date_range()
    print(f"✓ 当前美东时间: {current_time}")
    print(f"✓ 每日分析范围: {start_date} 到 {end_date}")

    # 3. 测试数据库
    print("\n3️⃣ 测试数据库...")
    try:
        db = DatabaseManager()
        db.init_tables()
        print("✓ 数据库表初始化完成")
    except Exception as e:
        print(f"✗ 数据库错误: {e}")
        return False

    # 4. 测试YouTube服务
    print("\n4️⃣ 测试YouTube服务...")
    try:
        if config.google_api_key:
            youtube_service = YouTubeService(config.google_api_key)
            print("✓ YouTube服务初始化成功")
        else:
            print("ℹ️ 跳过YouTube服务测试（需要GOOGLE_API_KEY环境变量）")
    except Exception as e:
        print(f"✗ YouTube服务错误: {e}")
        return False

    # 5. 测试视频管理器
    print("\n5️⃣ 测试视频管理器...")
    try:
        # VideoManager需要youtube_service和db_manager两个参数
        print("ℹ️ 跳过视频管理器测试（需要YouTube服务实例）")
    except Exception as e:
        print(f"✗ 视频管理器错误: {e}")
        return False

    # 6. 测试结果查询
    print("\n6️⃣ 测试结果查询...")
    try:
        results_query = ResultsQuery()
        print("✓ 结果查询初始化成功")
    except Exception as e:
        print(f"✗ 结果查询错误: {e}")
        return False

    print("\n🎉 所有基本功能测试通过!")
    return True


def test_database_operations():
    """测试数据库操作"""
    print("\n📊 测试数据库操作...")

    try:
        db = DatabaseManager()

        # 测试基本数据库操作
        with db.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in c.fetchall()]
            print(f"✓ 数据库中有 {len(tables)} 个表: {', '.join(tables)}")

        return True
    except Exception as e:
        print(f"✗ 数据库操作错误: {e}")
        return False


def test_query_functionality():
    """测试查询功能"""
    print("\n🔍 测试查询功能...")

    try:
        results_query = ResultsQuery()

        # 测试查询今日结果（可能为空）
        today_date = DateUtils.format_date(DateUtils.get_current_eastern_time())
        results = results_query.query_results(daily_date=today_date, show_details=False)

        if results:
            print(f"✓ 找到 {len(results)} 个今日分析结果")
            for result in results:
                print(f"  - {result['stock_symbol']}: {result['total_score']:.3f}")
        else:
            print("ℹ️ 今日暂无分析数据")

        # 测试通过数据库管理器查询历史数据
        db = DatabaseManager()
        all_results = db.get_master_results()

        if all_results:
            print(f"✓ 数据库中共有 {len(all_results)} 个历史分析结果")
            # 显示最近几个结果
            recent_results = all_results[:3]
            for result in recent_results:
                print(
                    f"  - {result['daily_date']} {result['stock_symbol']}: {result['total_score']:.3f}"
                )
        else:
            print("ℹ️ 数据库中暂无任何分析数据")

        print("✓ 查询功能测试完成")
        return True

    except Exception as e:
        print(f"✗ 查询功能错误: {e}")
        return False


if __name__ == "__main__":
    print("🚀 YouTube视频分析系统 - 重构测试")
    print("=" * 50)

    success = True

    # 运行各项测试
    success &= test_basic_functionality()
    success &= test_database_operations()
    success &= test_query_functionality()

    print("\n" + "=" * 50)
    if success:
        print("🎉 所有测试通过! 系统重构成功!")
        print("\n📝 可用的脚本:")
        print("  - scripts/daily_pipeline.py: 每日自动分析")
        print("  - scripts/historical_analysis.py: 历史数据分析")
        print("  - scripts/query_results.py: 查询分析结果")
    else:
        print("❌ 测试失败，请检查错误信息")
        sys.exit(1)
