# 快速上手指南

## 🚀 5分钟快速开始

### 第一步：安装依赖（2分钟）

```bash
# 激活你的Python环境（推荐Python 3.10）
conda activate oxy_competition  # 或你的环境名

# 安装所有依赖
pip install -r requirements.txt
```

### 第二步：配置API密钥（1分钟）

```bash
# 复制配置模板
cp env_template.txt .env

# 编辑.env文件，填入你的OpenAI API密钥
# 至少需要配置这三项：
# DEFAULT_LLM_API_KEY=sk-your-key-here
# MULTIMODAL_LLM_API_KEY=sk-your-key-here
# DEFAULT_LLM_MODEL_NAME=gpt-4
```

### 第三步：测试运行（2分钟）

```bash
# 测试单个任务（快速验证系统是否正常）
python test_single_task.py

# 如果成功，你会看到任务的处理过程和结果
```

## ✅ 系统验证

如果看到类似输出，说明系统运行正常：

```
2025-01-01 12:00:00 - INFO - 测试任务: 8ef8104b-6fea-4d68-bf25-9544f256df23
2025-01-01 12:00:01 - INFO - 问题: 100桶水中混有1桶剧毒...
2025-01-01 12:00:05 - INFO - 任务路由到: code_agent
2025-01-01 12:00:15 - INFO - ✓ 任务完成
================================================================================
生成答案: 6
================================================================================
标准答案: 6
✓ 答案完全匹配!
```

## 📊 正式运行

### 在验证集上测试（有标准答案，用于调试）

```bash
python main.py --mode valid --output result_valid.jsonl
```

这会处理100个验证集任务，可以对比标准答案。

### 生成测试集结果（用于提交）

```bash
python main.py --mode test --output result.jsonl
```

这会处理200个测试集任务，生成提交文件 `result.jsonl`。

## 📁 关键文件

创建完成后的文件结构：

```
oxygent/
├── main.py                    # 主程序
├── test_single_task.py        # 单任务测试
├── config.py                  # 配置
├── orchestrator.py            # 主控逻辑
├── .env                       # 你的API密钥配置（需要创建）
├── tools/                     # 工具集
│   ├── multimodal_tools.py   # PDF/图片/视频/音频
│   └── web_tools.py          # 网页浏览/搜索
├── processors/               # 处理器
│   ├── task_loader.py       # 任务加载
│   ├── result_formatter.py  # 结果格式化
│   └── result_writer.py     # 结果输出
└── 初赛数据集/
    ├── test/data.jsonl      # 测试集（200个任务）
    └── valid/data.jsonl     # 验证集（100个任务）
```

## 🎯 预期结果

- **验证集**: 约60-70%准确率
- **处理时间**: 30-60分钟（100个任务）
- **输出文件**: `result.jsonl` 或 `result_valid.jsonl`

## ⚠️ 常见问题

### 问题1：ModuleNotFoundError

**解决**：确保安装了所有依赖
```bash
pip install -r requirements.txt
```

### 问题2：API Key错误

**解决**：检查 `.env` 文件中的API密钥是否正确

### 问题3：文件路径错误

**解决**：确保在 `oxygent` 目录下运行脚本

### 问题4：网络超时

**解决**：检查网络连接，或增加超时时间（在config.py中修改TASK_TIMEOUT）

## 📖 更多文档

- **详细使用**: 查看 `USAGE_GUIDE.md`
- **系统架构**: 查看 `README_COMPETITION.md`
- **项目总结**: 查看 `PROJECT_SUMMARY.md`

## 💡 使用技巧

1. **先测试单个任务**：确保系统工作正常
2. **查看日志**：所有执行细节都在 `task_processing.log`
3. **增量运行**：结果实时保存，中断后可继续
4. **调优配置**：根据需要调整 `config.py` 中的参数

## 🎉 开始使用

你已经准备好了！现在就可以运行系统处理任务。

祝比赛顺利！

