#!/bin/bash
# 快速启动脚本

# 检查是否激活了虚拟环境
if [ -z "$VIRTUAL_ENV" ] && [ -z "$CONDA_DEFAULT_ENV" ]; then
    echo "警告: 未检测到虚拟环境。建议先激活虚拟环境。"
    echo "例如: conda activate oxy_competition"
    echo ""
fi

# 检查.env文件
if [ ! -f .env ]; then
    echo "错误: 未找到.env配置文件"
    echo "请复制 env_template.txt 为 .env 并配置你的API密钥"
    exit 1
fi

# 显示菜单
echo "======================================"
echo "京东多智能体挑战赛 - 任务处理系统"
echo "======================================"
echo ""
echo "请选择运行模式:"
echo "1. 在验证集上测试 (用于开发调试)"
echo "2. 处理测试集 (生成提交结果)"
echo "3. 测试单个任务"
echo "4. 安装依赖"
echo ""
read -p "请输入选项 (1-4): " choice

case $choice in
    1)
        echo "在验证集上运行..."
        python main.py --mode valid --output result_valid.jsonl
        ;;
    2)
        echo "处理测试集..."
        python main.py --mode test --output result.jsonl
        ;;
    3)
        read -p "请输入任务ID: " task_id
        python test_single_task.py $task_id
        ;;
    4)
        echo "安装依赖..."
        pip install -r requirements.txt
        ;;
    *)
        echo "无效选项"
        exit 1
        ;;
esac

