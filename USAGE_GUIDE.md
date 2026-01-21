# 使用指南

## 安装步骤

### 1. 环境准备

```bash
# 方式一：使用conda
conda create -n oxy_competition python=3.10
conda activate oxy_competition

# 方式二：使用uv（更快）
uv venv .venv --python 3.10
source .venv/bin/activate  # Linux/Mac
# 或
.venv\Scripts\activate  # Windows
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置API密钥

复制 `env_template.txt` 为 `.env`，然后填入你的API配置：

```bash
cp env_template.txt .env
```

编辑 `.env` 文件：

```
DEFAULT_LLM_API_KEY=sk-your-openai-api-key
DEFAULT_LLM_BASE_URL=https://api.openai.com/v1
DEFAULT_LLM_MODEL_NAME=gpt-4

MULTIMODAL_LLM_API_KEY=sk-your-openai-api-key
MULTIMODAL_LLM_BASE_URL=https://api.openai.com/v1
MULTIMODAL_LLM_MODEL_NAME=gpt-4o
```

## 使用方法

### 快速开始（使用启动脚本）

```bash
chmod +x run.sh
./run.sh
```

然后按照菜单选择操作。

### 命令行使用

#### 1. 测试单个任务

适合开发调试时快速验证：

```bash
# 使用第一个任务测试
python test_single_task.py

# 指定任务ID测试
python test_single_task.py 8ef8104b-6fea-4d68-bf25-9544f256df23
```

#### 2. 在验证集上运行

用于开发阶段，可以对比标准答案：

```bash
python main.py --mode valid --output result_valid.jsonl
```

#### 3. 生成测试集结果

用于生成最终提交的结果：

```bash
python main.py --mode test --output result.jsonl
```

## 输出说明

### 日志文件

- `task_processing.log` - 详细的执行日志，包含所有决策过程

### 结果文件

- `result.jsonl` - JSONL格式的结果文件，每行一个任务结果

格式示例：
```json
{"task_id": "task_id_1", "answer": "答案内容"}
{"task_id": "task_id_2", "answer": "答案内容"}
```

## 系统工作流程

```
1. 读取任务
   ↓
2. 任务分诊（Orchestrator）
   - 检查是否有文件 → FileAgent
   - 检查是否有URL → WebAgent
   - 检查关键词 → CodeAgent/WebAgent
   ↓
3. 专家Agent执行
   - FileAgent: 处理PDF、图片、视频、Office文档等
   - WebAgent: 网页搜索、浏览、信息提取
   - CodeAgent: Python代码执行、Shell命令
   ↓
4. 结果格式化
   - 提取格式要求（仅输出数字、小写等）
   - 应用格式规则
   - LLM辅助格式化
   ↓
5. 保存结果
   - 实时写入JSONL文件
   - 记录执行日志
```

## 任务类型处理示例

### 1. 文件处理任务

**任务示例：**
```
query: "请分析图片中的人物身份"
file_name: "20240414fa6.jpg"
```

**处理流程：**
1. Orchestrator识别有文件，路由到FileAgent
2. FileAgent调用 `analyze_image` 工具
3. 使用多模态LLM分析图片
4. 返回人物身份信息

### 2. 网页信息提取

**任务示例：**
```
query: "https://item.jd.com/7307091.html 商品中的'问大家'栏目里..."
```

**处理流程：**
1. Orchestrator识别URL，路由到WebAgent
2. WebAgent调用 `browse_web` 访问页面
3. 使用 `extract_from_webpage` 提取特定信息
4. 返回提取结果

### 3. 计算任务

**任务示例：**
```
query: "假设一个物体从无限高平台下落，多久能达到光速？"
```

**处理流程：**
1. Orchestrator识别"计算"关键词，路由到CodeAgent
2. CodeAgent生成Python计算代码
3. 执行代码获取结果
4. 格式化为数字答案

### 4. 复杂推理任务

**任务示例：**
```
query: "100桶水中混有1桶剧毒，用多少只兔子能在48小时内找出？"
```

**处理流程：**
1. 路由到CodeAgent
2. 生成逻辑推理代码
3. 或使用LLM直接推理
4. 返回答案

## 性能优化建议

### 1. 模型选择

- 简单任务（level 1）: gpt-3.5-turbo
- 中等任务（level 2）: gpt-4
- 复杂任务（level 3）: gpt-4 或 claude-3-opus

可在 `config.py` 中根据任务难度动态选择模型。

### 2. 并行处理

修改 `main.py` 支持异步并发：

```python
# 使用asyncio.gather并发处理多个任务
tasks_batch = tasks[i:i+batch_size]
results = await asyncio.gather(*[orchestrator.process_task(t) for t in tasks_batch])
```

### 3. 缓存机制

对于重复的网页访问或文件处理，可以添加缓存：

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def cached_browse_web(url):
    return browse_web(url)
```

## 故障处理

### 常见问题

**1. ModuleNotFoundError: No module named 'XXX'**

解决：安装缺失的依赖
```bash
pip install XXX
```

**2. API调用失败**

检查：
- API密钥是否正确
- 网络连接是否正常
- API余额是否充足

**3. 文件路径错误**

确保：
- 文件在 `初赛数据集/test/files` 或 `初赛数据集/valid/files` 目录
- 文件名与JSONL中的file_name字段一致

**4. 任务超时**

调整配置：
```python
# 在config.py中
TASK_TIMEOUT = 600  # 增加到10分钟
```

## 调试技巧

### 1. 查看详细日志

```bash
tail -f task_processing.log
```

### 2. 单步调试

在代码中添加断点：
```python
import pdb; pdb.set_trace()
```

### 3. 只处理特定难度的任务

修改 `main.py`：
```python
tasks = [t for t in tasks if t.get('level') == '1']  # 只处理level 1的任务
```

### 4. 跳过已处理的任务

```python
# 读取已有结果
processed_ids = set()
if os.path.exists(output_path):
    with jsonlines.open(output_path) as reader:
        for result in reader:
            processed_ids.add(result['task_id'])

# 过滤
tasks = [t for t in tasks if t['task_id'] not in processed_ids]
```

## 提交准备

### 1. 验证结果格式

```bash
# 检查结果文件
python -c "import jsonlines; list(jsonlines.open('result.jsonl'))"
```

### 2. 统计结果

```python
import jsonlines

results = list(jsonlines.open('result.jsonl'))
print(f"总任务数: {len(results)}")
print(f"有答案的任务: {len([r for r in results if r['answer']])}")
print(f"空答案的任务: {len([r for r in results if not r['answer']])}")
```

### 3. 生成脱敏文件

按照比赛要求运行脱敏脚本：
```bash
python 初赛数据集/desensitize_data.py --directory=./cache_dir/local_es_data/ --prefix=my_submission
```

## 进阶配置

### 自定义Agent

在 `orchestrator.py` 的 `create_oxy_space()` 中添加新的Agent：

```python
oxy.ReActAgent(
    name="my_custom_agent",
    desc="自定义Agent的描述",
    tools=["my_custom_tools"],
    llm_model="default_llm",
)
```

### 自定义工具

在 `tools/` 目录下创建新工具并注册到Agent。

### 自定义格式化规则

在 `processors/result_formatter.py` 中添加新的格式化逻辑。

## 性能基准

在验证集上的预期性能（100个任务）：

- **处理时间**: 约30-60分钟（取决于网络和API速度）
- **目标准确率**: 60%+ （level 1: 80%+, level 2: 60%+, level 3: 40%+）

## 技术支持

遇到问题时：
1. 查看 `task_processing.log` 日志
2. 检查 `README_COMPETITION.md` 中的故障排查部分
3. 使用 `test_single_task.py` 单独测试问题任务

