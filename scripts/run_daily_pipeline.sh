#!/bin/zsh

# --- 脚本安全设置 ---
# -e: 任何命令失败(返回非零退出码)则立即退出
# -o pipefail: 管道中的任何一个命令失败，则整个管道都视为失败
set -e
set -o pipefail

# --- 配置变量 (以后只需要在这里修改路径) ---
PROJECT_DIR="/Users/wangzihan/Desktop/quant-agent"
PYTHON_EXEC="/Users/wangzihan/miniforge3/envs/quant/bin/python"
PYTHON_SCRIPT="${PROJECT_DIR}/scripts/daily_pipeline.py"

# --- 脚本主逻辑 ---
# 记录脚本启动和接收到的所有参数($@)
echo "============================================================"
echo "Job started at: $(date)"
echo "Running script: $0"
echo "Arguments received: $@"
echo "------------------------------------------------------------"

# 切换到项目目录，如果失败，脚本会因为 set -e 而中止
cd "$PROJECT_DIR"
echo "Changed directory to: $(pwd)"

# 执行 Python 脚本，并将所有传递给此脚本的参数($@)原封不动地传递给 Python
# "$@" 会智能地处理带空格的参数等情况
echo "Executing command: $PYTHON_EXEC $PYTHON_SCRIPT $@"
"$PYTHON_EXEC" "$PYTHON_SCRIPT" "$@"

# 捕获 Python 脚本的退出码
exit_code=$?

# 根据退出码判断并记录最终状态
if [ $exit_code -eq 0 ]; then
    echo "------------------------------------------------------------"
    echo "✅ Python script finished successfully."
    echo "Job finished at: $(date)"
    echo "============================================================"
    exit 0
else
    echo "------------------------------------------------------------"
    echo "❌ ERROR: Python script failed with exit code $exit_code."
    echo "Job failed at: $(date)"
    echo "============================================================"
    exit $exit_code
fi