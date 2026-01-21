# 京东网站知识库

## 概述

为了提高效率和准确性，我们创建了京东相关网站的知识库，避免不必要的搜索和错误的网站识别。

## 两个核心问题及解决方案

### 问题1：knowledge_tools没有被很好地使用

**原因分析**：
- 工具虽然注册了，但Agent不知道何时使用
- 没有明确的优先级指示

**解决方案**：
1. **在oxy_space中注册知识库**：
   ```python
   from tools.knowledge_tools import knowledge_hub
   
   oxy_space = [
       knowledge_hub,  # 添加知识库
       multimodal_tools,
       web_tools,
       ...
   ]
   ```

2. **web_agent添加知识库工具**：
   ```python
   oxy.ReActAgent(
       name="web_agent",
       tools=["knowledge_hub", "web_tools"],  # 包含知识库
       ...
   )
   ```

3. **自定义web_agent的prompt（关键！）**：
   ```python
   oxy.ReActAgent(
       name="web_agent",
       prompt="""你是一个网络信息检索专家。
   
   【关键规则】
   1. **京东相关任务优先使用知识库**：
      - 如果问题涉及京东金融、京东科技、京东物流、京东集团等官网
      - 立即使用 query_jd_website 工具，参数为公司名称（如"京东金融"）
      - 不要使用搜索引擎查找京东相关网站，直接用知识库获取
   ...""",
   )
   ```

### 问题2：Agent不知道上一步做了什么

**现象**：
```
Agent输出: "你能告诉我上一步我们具体做了什么任务，以及目前的进展情况吗？"
```

**原因分析**：
- 虽然传递了`from_trace_id`，但"继续执行"的提示词太简短
- Agent只看到"请继续"，看不到之前的进展

**解决方案**：
在"继续执行"时提供上下文摘要：

```python
if context.get("is_continuing"):
    # 获取上一次的执行结果，提供上下文
    last_result = ""
    if context["execution_history"]:
        last_result = context["execution_history"][-1].get("result", "")[:200]
    
    execution_parts = [
        "请继续完成之前的任务，给出最终答案。",
        f"\n原始问题: {query}",
        f"\n上一步结果: {last_result}",  # 提供上下文！
        "\n【重要】不要重新规划，基于上述进展继续推进，给出最终答案。"
    ]
```

**效果对比**：

之前（没有上下文）：
```
Orchestrator: "请继续完成之前的任务"
Agent: "什么任务？我不知道上一步做了什么" ❌
```

现在（有上下文）：
```
Orchestrator: 
  "请继续完成之前的任务
   原始问题: 京东科技的使命愿景是什么？
   上一步结果: 我找到了京东科技官网 https://www.jdt.com.cn"
   
Agent: "好的，我访问官网的使命愿景页面..." ✅
```

## 文件结构

```
knowledge/
├── jd_websites.json      # 京东网站知识库数据
└── README.md             # 本文档

tools/
└── knowledge_tools.py    # 知识库工具实现
```

## 知识库内容

### 京东相关公司及官网

```json
{
  "京东集团": "https://www.jd.com",
  "京东金融": "https://jr.jd.com",
  "京东科技": "https://www.jdt.com.cn",
  "京东物流": "https://www.jdl.com",
  "京东健康": "https://www.jdhealth.com",
  "京东云": "https://www.jdcloud.com"
}
```

### 可用工具

1. **query_jd_website(company_name)**
   - 查询京东相关公司的官网信息
   - 参数：公司名称，如"京东金融"、"京东科技"
   - 返回：官网URL和详细信息

2. **list_jd_companies()**
   - 列出所有京东相关公司及其官网
   - 无参数
   - 返回：完整列表

## 使用示例

### 示例1：查询京东科技官网

**问题**：京东科技官网提到的使命愿景中的定位是什么？

**传统方式（容易出错）**：
```python
1. search_web("京东科技 官网")  # 可能找错网站
2. 从搜索结果中选择  # 可能选错
3. browse_web(选中的URL)
```

**使用知识库（准确高效）**：
```python
1. query_jd_website("京东科技")  # 直接获取：https://www.jdt.com.cn
2. browse_web("https://www.jdt.com.cn/about/vision")
```

### 示例2：区分京东子公司

**问题**：京东金融提供了哪些产品？

**知识库的优势**：
- 明确区分：京东金融 ≠ 京东科技 ≠ 京东健康
- 直接给出正确的官网：https://jr.jd.com
- 避免混淆不同子公司的信息

## 工作流程

```
检测到京东相关问题
  ↓
判断：是否京东公司/业务？
  ├─ 是 → query_jd_website("公司名")
  │       ↓
  │      获取官网URL
  │       ↓
  │      browse_web(URL) 提取内容
  │       ↓
  │      分析并给出答案
  │
  └─ 否 → search_web() 使用搜索引擎
          ↓
         ...
```

## 优势总结

### 1. 效率提升
- ✅ 无需搜索：直接获取官网，节省1-2步
- ✅ 减少token：避免搜索结果的冗余内容
- ✅ 快速响应：本地查询，毫秒级返回

### 2. 准确性提升
- ✅ 避免混淆：明确区分各京东子公司
- ✅ 官方来源：确保URL准确无误
- ✅ 减少错误：不会访问错误的网站

### 3. 可扩展性
- ✅ 易于维护：在JSON文件中更新
- ✅ 易于扩展：可添加更多公司和网站
- ✅ 复用性强：可用于其他相似任务

## 维护指南

### 添加新公司

编辑`knowledge/jd_websites.json`：

```json
{
  "companies": {
    "新公司名": {
      "keywords": ["新公司名", "别名"],
      "main_site": "https://...",
      "description": "描述"
    }
  }
}
```

### 更新工具

如需添加新工具，在`tools/knowledge_tools.py`中：

```python
@knowledge_hub.tool("工具描述")
def new_tool(param: str) -> str:
    """工具函数"""
    knowledge = load_jd_knowledge()
    # 实现逻辑
    return result
```

## 测试验证

运行测试：
```bash
cd /mnt/d/ABdocument/oxygent
python3 tools/knowledge_tools.py
```

预期输出：
```
=== 测试1: 查询京东金融 ===
✓ 找到 京东金融 的官网信息：
官网: https://jr.jd.com
描述: 京东金融官网，提供金融产品服务

=== 测试2: 查询京东科技 ===
✓ 找到 京东科技 的官网信息：
官网: https://www.jdt.com.cn
...
```

## 总结

**两个关键改进**：

1. **知识库集成**
   - 注册到oxy_space
   - 添加到web_agent工具列表
   - 自定义prompt明确优先级

2. **上下文传递**
   - 继续执行时提供上一步结果
   - 包含原始问题作为参考
   - Agent能基于进展继续工作

这两个改进大幅提升了系统的效率和准确性，特别是在处理京东相关任务时！

