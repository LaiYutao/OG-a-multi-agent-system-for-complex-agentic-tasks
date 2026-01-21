# 京东多智能体挑战赛 - 多智能体系统实现

## 项目概述

基于OxyGent框架开发的多智能体协作系统，用于参加京东多智能体挑战赛。系统采用分层协作架构，包含专家智能体、任务路由、结果格式化等核心功能。

## 系统架构

```
┌─────────────────────────────────────────┐
│   OrchestratorAgent (主控智能体)         │
│   - 任务分类路由                         │
│   - 结果审查与格式化                     │
│   - 兜底策略                             │
└──────────────┬──────────────────────────┘
               │
    ┌──────────┴──────────┬──────────────┐
    │                     │              │
┌───▼────┐         ┌─────▼──┐      ┌────▼────┐
│FileAgent│        │WebAgent│      │CodeAgent│
│文件专家 │        │网络专家│      │代码专家 │
└────┬───┘        └────┬───┘      └────┬────┘
     │                 │                │
┌────▼─────────────────▼────────────────▼────┐
│         工具箱 (ToolBox)                     │
│  - 多模态工具 (PDF/图片/音频/视频)           │
│  - 网络工具 (浏览器/搜索)                   │
│  - 代码执行工具 (Python/Shell)              │
└──────────────────────────────────────────┘
```

## 文件结构

```
oxygent/
├── main.py                    # 主入口文件
├── config.py                  # 配置文件
├── orchestrator.py            # 主控逻辑
├── requirements.txt           # 依赖清单
├── .env                       # 环境变量配置
├── agents/                    # 智能体模块
│   └── __init__.py
├── tools/                     # 自定义工具
│   ├── __init__.py
│   ├── multimodal_tools.py   # 多模态工具
│   └── web_tools.py          # 网络工具
├── processors/               # 任务处理器
│   ├── __init__.py
│   ├── task_loader.py       # 任务加载
│   ├── result_formatter.py  # 结果格式化
│   └── result_writer.py     # 结果写入
└── 初赛数据集/               # 数据集
    ├── test/
    │   ├── data.jsonl
    │   └── files/
    └── valid/
        ├── data.jsonl
        └── files/
```

## 快速开始

### 1. 安装依赖

```bash
# 创建虚拟环境（推荐）
conda create -n oxy_competition python=3.10
conda activate oxy_competition

# 或者使用uv
uv venv .venv --python 3.10
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

创建 `.env` 文件：

```bash
# LLM配置
DEFAULT_LLM_API_KEY=your_api_key_here
DEFAULT_LLM_BASE_URL=https://api.openai.com/v1
DEFAULT_LLM_MODEL_NAME=gpt-4

# 多模态LLM配置（用于图片、音频、视频理解）
MULTIMODAL_LLM_API_KEY=your_api_key_here
MULTIMODAL_LLM_BASE_URL=https://api.openai.com/v1
MULTIMODAL_LLM_MODEL_NAME=gpt-4o

# 搜索引擎配置（可选）
SEARCH_API_KEY=your_google_search_api_key
SEARCH_ENGINE_ID=your_search_engine_id
```

### 3. 运行任务

**在验证集上测试：**
```bash
python main.py --mode valid
```

**处理测试集：**
```bash
python main.py --mode test --output result.jsonl
```

**测试单个任务：**
```bash
python main.py --mode single --task-id <task_id>
```

## 核心功能

### 1. 任务路由策略

系统根据以下优先级自动路由任务到合适的专家Agent：

1. **文件优先原则**：如果`file_name`非空，路由到`FileAgent`
2. **URL规则**：如果query包含URL，路由到`WebAgent`
3. **关键词分析**：
   - 包含"计算"、"代码"等 → `CodeAgent`
   - 包含"搜索"、"是什么"等 → `WebAgent`
4. **默认**：路由到`WebAgent`进行网络搜索

### 2. 多模态工具

支持以下文件类型的处理：

- **PDF文件**：`read_pdf` - 提取文本内容
- **图片**：`analyze_image` - 使用多模态LLM理解图片
- **音频**：`transcribe_audio` - 转录为文字
- **视频**：`analyze_video` - 提取关键帧并分析
- **Office文档**：
  - `read_docx` - Word文档
  - `read_excel` - Excel文件
  - `read_pptx` - PowerPoint文件

### 3. 网络工具

- **搜索**：`search_web` - 网络搜索
- **浏览**：`browse_web` - 访问网页并提取内容
- **提取**：`extract_from_webpage` - 使用CSS选择器或XPath提取信息
- **结构化提取**：`extract_structured_info` - 智能提取产品信息等

### 4. 结果格式化

系统自动识别query中的格式要求：

- "仅输出数字" → 只返回数字
- "小写英文" → 转换为小写
- "大写" → 转换为大写
- "用原文回答" → 保持原文格式
- "英文逗号间隔" → 使用逗号分隔

### 5. 兜底策略

当专家Agent执行失败时，系统会：
1. 使用强力LLM直接回答
2. 基于常识进行推测
3. 确保不留空白答案

## 开发指南

### 添加新工具

在 `tools/` 目录下创建新的工具文件：

```python
from oxygent.oxy import FunctionHub
from pydantic import Field

my_tools = FunctionHub(name="my_tools")

@my_tools.tool(description="工具描述")
def my_function(param: str = Field(description="参数描述")) -> str:
    # 实现逻辑
    return result
```

然后在 `orchestrator.py` 的 `create_oxy_space()` 中注册。

### 调整任务路由

修改 `orchestrator.py` 中的 `_triage_task()` 方法。

### 优化格式化

修改 `processors/result_formatter.py` 中的格式化逻辑。

## 注意事项

1. **API密钥**：确保配置了有效的LLM API密钥
2. **文件路径**：文件路径需要相对于数据集目录
3. **超时控制**：复杂任务可能需要较长时间
4. **日志记录**：所有执行过程都会记录在 `task_processing.log`
5. **增量保存**：结果会实时写入，防止中断丢失

## 依赖库说明

核心依赖：
- `oxygent` - 多智能体框架
- `openai` - LLM API
- `PyPDF2` / `pdfplumber` - PDF处理
- `pillow` - 图片处理
- `opencv-python` - 视频处理
- `beautifulsoup4` - 网页解析
- `pandas` - 数据处理

可选依赖：
- `playwright` - 高级网页渲染
- `duckduckgo-search` - 免费搜索API

## 故障排查

### 问题1: LLM API调用失败

- 检查API密钥是否正确
- 检查网络连接
- 查看日志中的错误详情

### 问题2: 文件读取失败

- 确认文件路径正确
- 检查文件格式是否支持
- 查看是否缺少相关依赖库

### 问题3: 任务执行超时

- 增加 `TASK_TIMEOUT` 配置
- 检查网络连接
- 考虑使用更强大的LLM模型

## 性能优化

1. **并行处理**：可以修改代码支持多任务并行
2. **缓存机制**：对重复查询进行缓存
3. **模型选择**：根据任务难度选择不同模型
4. **工具优化**：优化特定工具的实现效率

## 联系方式

如有问题，请查看日志文件或联系开发者。

