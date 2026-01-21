# 故障排查指南

## 问题：执行任务失败 - 'MAS' object has no attribute 'run'

### 问题描述
```
ERROR - 执行任务失败: 'MAS' object has no attribute 'run'
```

### 原因
早期版本的代码使用了错误的方法 `mas.run()`，但OxyGent的MAS对象没有这个方法。

### 解决方案
✅ 已修复！使用正确的方法：`mas.chat_with_agent(payload={'query': query})`

修改位置：`orchestrator.py` 第104-119行

---

## 问题：兜底策略返回空答案

### 问题描述
当Agent执行失败时，兜底策略被触发，但返回的答案为空。

### 可能原因
1. LLM API调用失败
2. API密钥未配置或无效
3. 网络连接问题
4. 格式化器将答案清空了

### 检查步骤

#### 1. 检查API配置
```bash
# 查看.env文件
cat .env

# 确保这些变量已设置
DEFAULT_LLM_API_KEY=sk-...
DEFAULT_LLM_BASE_URL=https://api.openai.com/v1
DEFAULT_LLM_MODEL_NAME=gpt-4
```

#### 2. 测试API连接
```python
from openai import OpenAI
import os

client = OpenAI(
    api_key=os.getenv("DEFAULT_LLM_API_KEY"),
    base_url=os.getenv("DEFAULT_LLM_BASE_URL")
)

response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "测试"}],
    max_tokens=10
)

print(response.choices[0].message.content)
```

#### 3. 查看详细日志
```bash
# 查看日志文件
tail -f task_processing.log

# 搜索错误信息
grep "ERROR" task_processing.log
grep "兜底策略" task_processing.log
```

---

## 问题：任务瞬间退出

### 问题描述
系统启动后，任务立即结束，没有实际执行。

### 可能原因
1. MAS对象方法调用错误（已修复）
2. Agent配置有问题
3. 工具未正确注册

### 解决方案

#### 检查Agent配置
确保在 `orchestrator.py` 中正确配置了agents：

```python
oxy_space = [
    # LLM必须先配置
    oxy.HttpLLM(
        name="default_llm",
        api_key=...,
        base_url=...,
        model_name=...,
    ),
    
    # 工具
    multimodal_tools,
    web_tools,
    preset_tools.python_tools,
    
    # Agent（注意依赖顺序）
    oxy.ReActAgent(name="file_agent", ...),
    oxy.ReActAgent(name="web_agent", ...),
    oxy.ReActAgent(name="code_agent", ...),
    
    # Master Agent必须最后
    oxy.ReActAgent(is_master=True, name="master_agent", ...),
]
```

---

## 问题：导入错误 - ModuleNotFoundError

### 问题描述
```
ModuleNotFoundError: No module named 'XXX'
```

### 解决方案

#### 方案1：安装缺失的包
```bash
pip install XXX
```

#### 方案2：重新安装所有依赖
```bash
pip install -r requirements.txt
```

#### 方案3：检查虚拟环境
```bash
# 确认虚拟环境已激活
which python
# 应该显示虚拟环境路径

# 如果没有激活
conda activate oxy_competition
# 或
source .venv/bin/activate
```

---

## 问题：工具调用失败

### 问题描述
Agent无法调用工具，或工具执行失败。

### 排查步骤

#### 1. 检查工具注册
```python
# 在orchestrator.py的create_oxy_space()中确认
from tools.multimodal_tools import multimodal_tools
from tools.web_tools import web_tools

# 应该在oxy_space列表中
oxy_space = [
    ...,
    multimodal_tools,  # ✓
    web_tools,         # ✓
    ...
]
```

#### 2. 检查工具路径
```bash
# 确认文件存在
ls -la tools/multimodal_tools.py
ls -la tools/web_tools.py
```

#### 3. 测试单个工具
```python
from tools.multimodal_tools import multimodal_tools

# 查看工具列表
print(multimodal_tools.get_tool_descriptions())
```

---

## 问题：文件路径错误

### 问题描述
```
Error: 文件 XXX 不存在
```

### 解决方案

#### 1. 检查文件位置
```bash
# 确认文件在正确的目录
ls -la 初赛数据集/test/files/
ls -la 初赛数据集/valid/files/
```

#### 2. 检查路径配置
在 `config.py` 中：
```python
TEST_FILES_DIR = "./初赛数据集/test/files"
VALID_FILES_DIR = "./初赛数据集/valid/files"
```

#### 3. 使用绝对路径
如果相对路径有问题，可以修改为绝对路径：
```python
import os
TEST_FILES_DIR = os.path.join(os.getcwd(), "初赛数据集/test/files")
```

---

## 问题：网络请求超时

### 问题描述
```
Error: 搜索失败 - Timeout
```

### 解决方案

#### 1. 增加超时时间
在 `tools/web_tools.py` 中：
```python
response = requests.get(url, timeout=60)  # 增加到60秒
```

#### 2. 使用代理
```python
proxies = {
    'http': 'http://proxy:port',
    'https': 'http://proxy:port',
}
response = requests.get(url, proxies=proxies)
```

#### 3. 重试机制
```python
import time
for i in range(3):
    try:
        response = requests.get(url, timeout=30)
        break
    except Timeout:
        if i < 2:
            time.sleep(2)
            continue
        raise
```

---

## 调试技巧

### 1. 启用详细日志
在 `main.py` 中：
```python
logging.basicConfig(
    level=logging.DEBUG,  # 改为DEBUG
    ...
)
```

### 2. 单步调试
```python
# 在关键位置添加断点
import pdb; pdb.set_trace()
```

### 3. 打印中间结果
```python
logger.info(f"DEBUG: payload = {payload}")
logger.info(f"DEBUG: response = {response}")
```

### 4. 测试特定任务
```bash
# 只测试一个任务
python test_single_task.py <task_id>
```

---

## 常见问题FAQ

### Q: 如何跳过已处理的任务？
```python
# 在main.py中添加
processed_ids = set()
if os.path.exists(output_path):
    with jsonlines.open(output_path) as reader:
        for result in reader:
            processed_ids.add(result['task_id'])

tasks = [t for t in tasks if t['task_id'] not in processed_ids]
```

### Q: 如何限制只处理特定难度的任务？
```python
# 只处理level 1的任务
tasks = [t for t in tasks if t.get('level') == '1']
```

### Q: 如何查看Agent的决策过程？
查看 `task_processing.log`，里面包含了完整的执行轨迹。

### Q: 如何更换LLM模型？
在 `.env` 文件中修改：
```
DEFAULT_LLM_MODEL_NAME=gpt-3.5-turbo  # 改为其他模型
```

---

## 获取帮助

如果以上方法都无法解决问题：

1. **查看日志**：`tail -100 task_processing.log`
2. **搜索错误信息**：在日志中搜索 "ERROR" 或 "WARNING"
3. **使用测试脚本**：`python test_single_task.py` 测试单个任务
4. **检查配置**：确认所有环境变量都已正确设置

---

## 更新历史

- 2025-01-01: 修复MAS对象方法调用错误
- 2025-01-01: 增强兜底策略的错误处理

