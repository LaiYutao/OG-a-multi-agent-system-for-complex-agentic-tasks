# Planning（规划）与 Supervision（监督）机制

## 🎯 设计哲学

你提出的两个关键点揭示了**真正的多智能体系统**与简单工具调用的区别：

### 1. Planning（规划）
Master Agent不应该只是"路由器"，而应该是"项目经理"：
- 分析问题本质
- 制定详细计划
- 明确执行步骤
- 预期结果

### 2. Supervision（监督）
系统需要**自我审查**和**闭环反馈**：
- 检查执行结果是否符合计划
- 验证答案是否正确回答问题
- 提供具体的改进建议
- 支持返工和优化

## 📊 两种实现对比

### 简化版（orchestrator.py）- 快速但简单

```python
流程：
Task → Master Agent → Sub Agent → Answer
      (智能路由)    (执行)      (直接输出)
```

**特点**：
- ✅ 快速、高效
- ✅ 代码简洁
- ✅ 适合简单任务
- ❌ 缺少规划
- ❌ 没有监督
- ❌ 无法自我纠错

### 增强版（orchestrator_enhanced.py）- 完整但复杂

```python
流程：
Task → Planning → Execution → Supervision → Refinement → Answer
      (制定计划)  (按计划执行)  (审计检查)   (返工优化)  (格式化输出)
         ↑                                      │
         └──────────────反馈循环─────────────────┘
```

**特点**：
- ✅ 有详细规划
- ✅ 有监督审计
- ✅ 支持返工优化
- ✅ 更高准确率
- ❌ 更慢（多次LLM调用）
- ❌ 更高成本
- ❌ 代码复杂

## 🔍 增强版详细流程

### 阶段1: Planning（规划）

使用专门的LLM调用制定执行计划：

```python
async def _create_execution_plan(self, context):
    # 分析任务
    # - 问题类型
    # - 难度等级
    # - 可用资源
    # - 历史反馈（如果有返工）
    
    # 制定计划
    # 1. 问题分析
    # 2. 策略选择
    # 3. 执行步骤
    # 4. 预期结果
    
    return detailed_plan
```

**输出示例**：
```
问题分析: 这是一个二进制编码的逻辑推理问题

策略选择: 使用code_agent编程求解

执行步骤:
1. 理解问题：100桶水，1桶有毒，48小时2轮测试
2. 建模：每只兔子可以表示二进制的一位
3. 计算：log2(100) ≈ 6.64，需要7位
4. 编码：设计测试方案
5. 验证：确认7只兔子足够

预期结果: 7只兔子
```

### 阶段2: Execution（执行）

将计划传递给Master Agent执行：

```python
async def _execute_plan(self, plan, context):
    # 构建包含计划的查询
    query_with_plan = f"""
    执行计划:
    {plan}
    
    原始问题: {query}
    
    请按照计划执行
    """
    
    # 调用Master Agent
    result = await self.mas.chat_with_agent(payload={"query": query_with_plan})
    
    return result
```

### 阶段3: Supervision（监督）

审计执行结果：

```python
async def _supervise_execution(self, task, plan, result, context):
    # 审计维度
    # 1. 相关性：是否回答了问题？
    # 2. 完整性：是否完整？
    # 3. 正确性：逻辑是否合理？
    # 4. 格式：是否符合要求？
    
    audit_result = {
        "status": "ACCEPT" or "REJECT",
        "feedback": "具体的改进建议"
    }
    
    return audit_result
```

**审计示例**：
```json
{
    "status": "REJECT",
    "feedback": "回答是7只兔子，但计算有误。实际上log2(100)向上取整是7，但实际测试时6只兔子就够了（2^6=64 < 100 < 2^7=128，通过二进制编码可以区分100桶）。建议重新计算。"
}
```

### 阶段4: Refinement（返工）

如果审计不通过，重新规划和执行：

```python
while rework_count <= max_rework_count:
    # 1. Planning（考虑上次的反馈）
    plan = await _create_execution_plan(context)
    
    # 2. Execution
    result = await _execute_plan(plan, context)
    
    # 3. Supervision
    audit = await _supervise_execution(task, plan, result, context)
    
    if audit["status"] == "ACCEPT":
        return result  # 通过！
    else:
        # 记录反馈，进入下一轮
        context["audit_feedback"] = audit["feedback"]
        context["rework_count"] += 1
```

## 💡 核心优势

### 1. 自我纠错能力

**场景**：第一次执行出错

```
尝试1:
Plan: 使用code_agent计算
Result: "7只兔子"
Audit: REJECT - 计算错误，实际是6只
↓
尝试2:
Plan: 重新分析二进制编码（考虑审计反馈）
Result: "6只兔子"
Audit: ACCEPT ✅
```

### 2. 更深入的问题理解

Planning阶段强制LLM深入思考：
- 不是简单路由到某个Agent
- 而是理解问题本质
- 制定合理的解决策略
- 预期可能的结果

### 3. 质量保证

Supervision确保：
- 答案相关性（没有答非所问）
- 答案完整性（没有遗漏）
- 答案正确性（逻辑合理）
- 格式符合性（满足要求）

## 📊 性能对比（预估）

| 指标 | 简化版 | 增强版 |
|------|--------|--------|
| **准确率** | 65-70% | 75-85% |
| **处理速度** | 快（1次LLM） | 慢（3-5次LLM）|
| **API成本** | 低 | 中-高 |
| **复杂任务表现** | 中等 | 优秀 |
| **简单任务表现** | 好 | 好（但浪费） |
| **可调试性** | 中等 | 优秀 |

## 🎯 使用建议

### 使用简化版的场景：
- ✅ 任务简单，一次就能搞定
- ✅ 对速度要求高
- ✅ 成本敏感
- ✅ 开发测试阶段

### 使用增强版的场景：
- ✅ 任务复杂，需要多步推理
- ✅ 对准确率要求高（比赛！）
- ✅ 愿意付出更高成本
- ✅ 需要可解释性和可追溯性

## 🚀 如何切换

### 方案1：完全替换

```python
# main.py中
from orchestrator_enhanced import EnhancedTaskOrchestrator

runner = CompetitionRunner(...)
```

### 方案2：智能选择

根据任务难度自动选择：

```python
if task["level"] in ["3"]:  # 复杂任务
    orchestrator = EnhancedTaskOrchestrator(mas)
else:  # 简单任务
    orchestrator = TaskOrchestrator(mas)
```

### 方案3：混合策略

先用简化版快速处理，失败的用增强版重试：

```python
try:
    # 先用简化版
    answer = await simple_orchestrator.process_task(task)
    if validate(answer):
        return answer
except:
    # 失败后用增强版
    answer = await enhanced_orchestrator.process_task(task)
    return answer
```

## 🔧 进一步优化建议

### 1. 并行规划与执行

```python
# 可以并行创建多个计划，选择最优的
plans = await asyncio.gather(
    _create_plan_strategy_A(task),
    _create_plan_strategy_B(task),
    _create_plan_strategy_C(task)
)
best_plan = _select_best_plan(plans)
```

### 2. 增量式审计

不是一次性全部审计，而是：
```python
# 边执行边检查
for step in plan.steps:
    result = await execute_step(step)
    if not validate_step(result):
        adjust_plan()  # 动态调整
```

### 3. 学习历史经验

```python
# 记录成功的计划
if audit_result == "ACCEPT":
    save_successful_plan(task_type, plan)

# 下次遇到类似任务，优先使用成功的计划
similar_plan = find_similar_plan(current_task)
```

## 📝 总结

你的观点非常正确：

1. **Planning（规划）**：
   - Master Agent应该是"项目经理"，不只是"路由器"
   - 需要深入分析问题，制定详细计划
   - 这是提高准确率的关键

2. **Supervision（监督）**：
   - 系统需要自我检查能力
   - 形成闭环反馈机制
   - 支持自我纠错和优化

这两个功能在我的原始设计方案中都有，但在第一版实现时为了简化被删除了。

现在提供了两个版本：
- **简化版**（orchestrator.py）：快速开发、快速运行
- **增强版**（orchestrator_enhanced.py）：完整功能、更高准确率

**对于比赛**，建议使用增强版，虽然慢一些，但准确率的提升是值得的。

---

创建时间：2025-10-29
设计理念：Planning + Execution + Supervision + Refinement

