# 架构更新说明

## 🔄 重要变更：任务路由策略优化

### 问题分析

**之前的设计缺陷**：
1. Orchestrator使用简单的规则匹配预先路由任务
2. 没有使用LLM智能判断任务类型
3. 默认将所有不匹配的任务路由到web_agent（错误！）
4. 过度干预master_agent的决策权

**具体问题示例**：
```
任务：100桶水中混有1桶剧毒...问最少需要几只兔子？
错误路由：web_agent（因为没有触发任何规则，使用了默认值）
正确应该：code_agent（逻辑推理/编程求解）或master_agent直接回答
```

### ✅ 新架构设计

#### 核心思想：**信任master_agent的智能**

OxyGent框架的ReActAgent本身就具有强大的推理和决策能力，不应该在外层用简单规则限制它。

#### 新的工作流程

```
┌─────────────────────────────────────┐
│  1. 用户任务                         │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  2. Orchestrator                    │
│     - 构建增强的查询（添加上下文）   │
│     - 提供任务指引                   │
│     - 不再预先路由！                │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  3. Master Agent                    │
│     - 分析任务类型（LLM推理）        │
│     - 自主决策：                     │
│       ├─ 直接回答？                 │
│       ├─ 调用file_agent？           │
│       ├─ 调用web_agent？            │
│       └─ 调用code_agent？           │
└──────────────┬──────────────────────┘
               │
        ┌──────┴──────┬──────────┐
        │             │          │
┌───────▼──┐  ┌──────▼───┐  ┌──▼──────┐
│file_agent│  │web_agent │  │code_agent│
└──────────┘  └──────────┘  └──────────┘
```

### 📝 代码变更

#### 1. 移除了简单路由逻辑

**之前（错误）**：
```python
def _triage_task(self, query: str, file_name: str) -> str:
    if file_name:
        return "file_agent"
    if "http" in query:
        return "web_agent"
    if "计算" in query:
        return "code_agent"
    return "web_agent"  # ❌ 默认值导致错误
```

**现在（正确）**：
```python
# 完全移除了_triage_task方法
# 让master_agent自己决策
```

#### 2. 增强查询构建

**新增功能**：为master_agent提供充分的上下文

```python
def _build_enhanced_query(self, task: Dict) -> str:
    # 添加任务难度信息
    # 添加文件信息
    # 添加任务指引（帮助LLM理解如何选择）
    # 保留原始问题
```

**效果**：master_agent收到的query示例
```
[任务难度: 进阶任务]

任务说明：请仔细分析问题类型，选择最合适的方法来解决：
- 如果涉及文件（PDF、图片、视频、音频、Office文档），使用file_agent
- 如果需要网络搜索或访问网页，使用web_agent
- 如果需要编程计算、逻辑推理、数学运算，使用code_agent
- 如果是纯知识问答或逻辑推理，可以直接回答

问题: 100桶水中混有1桶剧毒...问最少需要几只兔子？
```

#### 3. 优化Agent配置

**Master Agent**：
```python
oxy.ReActAgent(
    is_master=True,
    name="master_agent",
    additional_prompt="""你是一个智能的任务协调者...
    
    重要提示：
    - 对于逻辑推理题，优先调用code_agent
    - 对于实时信息，调用web_agent
    - 对于多模态内容，调用file_agent
    """
)
```

**Code Agent**：
```python
oxy.ReActAgent(
    name="code_agent",
    desc="擅长：数学计算、算法实现、逻辑推理...",
    additional_prompt="""对于逻辑推理问题：
    1. 分析问题的数学或逻辑本质
    2. 编写Python代码求解
    3. 或通过严密推理给出答案"""
)
```

### 🎯 预期效果

#### 任务类型识别准确率提升

| 任务类型 | 之前 | 现在 |
|---------|------|------|
| 逻辑推理题 | ❌ web_agent | ✅ code_agent或直接回答 |
| 文件处理 | ✅ file_agent | ✅ file_agent |
| 网页信息 | ✅ web_agent | ✅ web_agent |
| 纯知识问答 | ❌ web_agent | ✅ 直接回答（更快）|

#### 性能优化

1. **减少不必要的工具调用**：简单问答直接回答，不用调用web_agent搜索
2. **更智能的决策**：LLM理解问题本质，而非关键词匹配
3. **更好的扩展性**：添加新Agent时无需修改路由规则

### 📊 对比测试

#### 实验兔问题

**之前的执行路径**：
```
Orchestrator(规则匹配) 
  → ❌ 路由到web_agent 
    → 搜索"实验兔问题" 
      → 可能找不到准确答案
```

**现在的执行路径**：
```
Master Agent(LLM推理)
  → ✅ 识别为逻辑推理题
    → 调用code_agent
      → 编写二进制编码求解代码
        → 正确答案：6只兔子
```

### 🔧 如果还需要预路由

如果某些特殊情况确实需要预路由（如性能优化），可以在`_build_enhanced_query`中添加**提示**而非**强制路由**：

```python
# 添加智能提示，但不强制
if "github.com" in query or "stackoverflow.com" in query:
    hint = "[提示: 这可能需要访问网页]"
elif re.search(r"\.(pdf|jpg|mp4|mp3|docx|xlsx)$", str(file_name)):
    hint = "[提示: 这需要处理文件]"
```

### 📌 总结

**核心原则**：
1. ✅ 信任OxyGent框架的智能
2. ✅ 让master_agent自主决策
3. ✅ 提供充分的上下文，而非限制决策
4. ✅ 通过prompt引导，而非规则约束

**结果**：
- 更智能的任务分配
- 更少的错误路由
- 更好的可扩展性
- 更快的响应速度（简单问题直接回答）

---

更新日期：2025-10-29
更新原因：修复逻辑推理任务被错误路由到web_agent的问题

