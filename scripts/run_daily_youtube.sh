#!/bin/zsh

# >>> conda initialize >>>
# !! Contents within this block are managed by 'conda init' !!
__conda_setup="$('/Users/wangzihan/miniforge3/bin/conda' 'shell.zsh' 'hook' 2> /dev/null)"
if [ $? -eq 0 ]; then
    eval "$__conda_setup"
else
    if [ -f "/Users/wangzihan/miniforge3/etc/profile.d/conda.sh" ]; then
        . "/Users/wangzihan/miniforge3/etc/profile.d/conda.sh"
    else
        export PATH="/Users/wangzihan/miniforge3/bin:$PATH"
    fi
fi
unset __conda_setup
# <<< conda initialize <<<

conda activate quant

# 进入指定目录
cd /Users/wangzihan/Desktop/quant-agent

# 运行 Python 脚本
/Users/wangzihan/miniforge3/envs/quant/bin/python /Users/wangzihan/Desktop/quant-agent/scripts/daily_pipeline.py --skip-master --skip-feishu