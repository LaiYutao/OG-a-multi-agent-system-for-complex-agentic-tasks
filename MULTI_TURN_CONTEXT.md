# 多轮执行上下文传递机制

## 问题背景

在之前的实现中，存在以下严重问题：

### 问题1：过早审计导致重新规划
```
Agent: "请打开第2条链接..."（执行中的中间状态）
Orchestrator: ✗ 审计不通过 → 回到原点重新规划
结果：浪费已有进展，降低成功率
```

### 问题2：上下文断裂
```
第1轮: Agent执行 → "我找到了3个链接"
第2轮: Agent继续 → "什么链接？" （看不到上一轮的内容）
结果：Agent无法继续之前的工作
```

## 解决方案

### 1. 智能审计 - 区分执行状态

#### 核心逻辑
```
执行完成 → 判断是否是最终答案
├── 不是最终答案（执行中）
│   ├── 检查致命错误（系统崩溃、文件不存在等）
│   │   ├── 有致命错误 → 重新规划
│   │   └── 无致命错误 → 继续执行（保持上下文）
│   └── 跳过严格审计
└── 是最终答案
    ├── 进行严格审计
    ├── 通过 → 格式化输出
    └── 不通过 → 重新规划
```

#### 关键方法

**`_is_final_answer(query, agent_response)`**
```python
判断Agent回复是否是最终答案：
- 规则1: 过短、包含"失败"/"错误" → 不是最终答案
- 规则2: 包含"请问"/"请确认"/"下一步" → 不是最终答案  
- 规则3: 使用LLM判断是"结论性答案"还是"中间步骤"
```

**`_check_fatal_errors(result)`**
```python
检查致命错误（真正无法恢复的错误）：
- ✓ 系统错误、崩溃、网络超时、权限拒绝
- ✗ 不包括：执行过程的引导语、思考过程
```

### 2. OxyGent框架的多轮对话支持

#### 框架能力

OxyGent框架内置了完整的多轮对话支持：

1. **from_trace_id**: 传递给`chat_with_agent`的payload参数
   ```python
   payload = {
       "query": "...",
       "from_trace_id": "上一轮的trace_id"
   }
   ```

2. **自动历史加载**: Agent会自动从Elasticsearch加载对话历史
   - `_get_history()`: 从ES检索会话历史
   - `short_memory`: 保持最近N轮对话
   - `session_name`: 标识会话身份

3. **trace树**: 通过trace_id构建对话DAG
   - `current_trace_id`: 当前节点ID
   - `root_trace_ids`: 会话树的所有根节点
   - `from_trace_id`: 父节点ID（用于继承上下文）

#### 实现方式

**执行上下文追踪**
```python
execution_context = {
    "is_continuing": False,     # 是否继续执行
    "last_trace_id": None,      # 上一轮的trace_id
    ...
}
```

**判断继续执行**
```python
if not is_final:
    execution_context["is_continuing"] = True
    continue  # 下一轮循环
```

**跳过重新规划**
```python
if execution_context["is_continuing"]:
    logger.info("🔄 继续执行当前任务，跳过重新规划（保持上下文连续性）")
    plan = execution_context["current_plan"]  # 使用之前的计划
else:
    plan = await self._create_execution_plan(...)  # 重新规划
```

**传递上下文**
```python
payload = {"query": execution_query}

# 🔄 如果是继续执行，传递from_trace_id
if context.get("is_continuing") and context.get("last_trace_id"):
    payload["from_trace_id"] = context["last_trace_id"]
    logger.info(f"🔗 继承对话上下文 (trace_id: ...)")

oxy_response = await self.mas.chat_with_agent(payload=payload)

# 保存trace_id供下次使用
if hasattr(oxy_response, 'oxy_request') and oxy_response.oxy_request:
    context["last_trace_id"] = oxy_response.oxy_request.current_trace_id
```

## 工作流程

### 完整流程图

```
开始
  ↓
制定计划 ← ──────────┐
  ↓                  │
执行计划              │
  ↓                  │
记录历史              │
  ↓                  │
判断是否最终答案       │
  ├─ 否（执行中）      │
  │   ↓               │
  │  检查致命错误      │
  │   ├─ 有 → 重新规划 ┘
  │   └─ 无 → 继续执行（跳过规划，传递trace_id）┐
  │           ↑                              │
  │           └──────────────────────────────┘
  │
  └─ 是（最终答案）
      ↓
     严格审计
      ├─ 通过 → 格式化 → 结束
      └─ 不通过 → 重新规划 ┘
```

### 示例场景

#### 场景1：正常多步执行
```
第1轮:
- 规划: "搜索公司官网 → 访问关于我们"
- 执行: Agent: "我搜索到3个结果，第2个是官网"
- 判断: 不是最终答案
- 决策: ✓ 无致命错误，继续执行

第2轮:
- 规划: 跳过（使用之前的计划）
- 执行: Agent看到历史"3个结果，第2个是官网" → "好的，我打开第2个链接..."
  （这里Agent能看到上一轮说的"第2个"是什么）
- 判断: 不是最终答案
- 决策: ✓ 无致命错误，继续执行

第3轮:
- 规划: 跳过
- 执行: Agent → "京东科技的使命是..."（完整答案）
- 判断: 是最终答案
- 审计: ✓ 通过 → 格式化输出
```

#### 场景2：遇到致命错误
```
第1轮:
- 执行: Agent → "系统错误: 无法连接到数据库"
- 判断: 不是最终答案
- 检查: ✗ 检测到致命错误 "无法连接"
- 决策: 重新规划（尝试其他方案）
```

## 优势总结

### 1. 效率提升
- ✅ 避免过早打断：不在执行中就重新规划
- ✅ 节省token：跳过重复规划
- ✅ 提高成功率：Agent能完成多步任务

### 2. 上下文连续性
- ✅ Agent能看到历史对话
- ✅ 可以引用之前的内容（如"第2个链接"）
- ✅ 支持复杂的多步推理

### 3. 智能审计
- ✅ 区分"执行中"和"最终答案"
- ✅ 只检查真正的致命错误
- ✅ 不过度挑剔中间步骤

## 关键日志标识

```
🔄 继续执行当前任务，跳过重新规划（保持上下文连续性）
🔗 继承对话上下文 (trace_id: xxx...)
📝 保存trace_id: xxx...
⏳ 检测到执行过程中的中间状态，继续执行（跳过严格审计）
✓ 无致命错误，继续执行（保持上下文）
📋 检测到最终答案，进行严格审计
⚠️ 检测到致命错误: xxx
```

## 注意事项

1. **ElasticSearch依赖**: OxyGent的历史存储依赖ES，需要确保ES正常运行
2. **short_memory_size**: Agent的记忆容量由`short_memory_size`控制（默认值）
3. **trace_id的生命周期**: trace_id在整个会话期间保持有效
4. **致命错误定义**: 谨慎定义致命错误，避免误判导致频繁重新规划

## 文件修改

- **orchestrator_enhanced.py**:
  - 添加`is_continuing`和`last_trace_id`到执行上下文
  - 修改主循环，在继续执行时跳过规划
  - 在`_execute_plan`中传递`from_trace_id`
  - 添加`_is_final_answer`和`_check_fatal_errors`方法
  - 修改审计逻辑，区分执行中和最终答案

## 测试建议

测试多轮执行的场景：
```bash
python test_single_task.py --task_id <复杂任务ID> --is_test
```

观察日志中的：
- 🔄 和 🔗 表示上下文传递正在工作
- ⏳ 表示跳过了严格审计
- 📋 表示检测到最终答案并进行审计

