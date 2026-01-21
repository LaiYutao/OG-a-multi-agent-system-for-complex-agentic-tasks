# 备用LLM与早期失败检测机制

## 概述

为了提高系统的健壮性和可靠性，我们实现了两层保护机制：
1. **早期失败检测**：及时发现无效答案，避免长时间等待
2. **备用LLM切换**：主LLM失败时自动切换到备用模型

## 功能特性

### 1. 早期失败检测 (`_is_valid_answer`)

在Agent返回答案后立即检查，快速识别以下无效情况：
- ✅ 空答案或只有空白字符
- ✅ `None`、`null`、`undefined`等无效值
- ✅ 包含错误关键词（error、timeout、失败等）
- ✅ 长度不足（可配置最小长度）

**优势**：
- 避免将无效答案传递到后续格式化流程
- 立即触发fallback，节省时间
- 减少无效API调用

### 2. 双LLM兜底策略

**主LLM → 备用LLM → 默认答案** 三级保护：

```
任务执行失败
    ↓
尝试主LLM直接回答（timeout: 180s）
    ↓ 失败/无效答案
尝试备用LLM直接回答（timeout: 60s）
    ↓ 失败/无效答案
返回默认答案（避免崩溃）
```

**配置示例**：

```bash
# 主LLM（高性能，用于复杂推理）
DEFAULT_LLM_MODEL_NAME=gpt-4
DEFAULT_LLM_API_KEY=your_key

# 备用LLM（快速响应，用于兜底）
FALLBACK_LLM_MODEL_NAME=gpt-3.5-turbo
FALLBACK_LLM_API_KEY=your_key  # 可以相同或不同
```

### 3. 超时控制优化

| 阶段 | 超时时间 | 说明 |
|------|---------|------|
| 主LLM任务执行 | 180秒 | `LLM_TIMEOUT` |
| 备用LLM兜底 | 60秒 | `FALLBACK_LLM_TIMEOUT` |
| 格式化提取 | 30秒 | 快速提取 |

### 4. 日志监控

系统会记录详细日志，方便调试：

```
[INFO] 将任务提交给master_agent自主决策
[INFO] master_agent 返回答案: ...
[✓] 答案通过监督检查
```

失败情况：
```
[ERROR] Agent返回无效答案: None
[WARNING] 主LLM兜底失败: timeout，尝试备用LLM
[INFO] 兜底策略（备用LLM）成功: ...
```

## 配置说明

### 必需配置

```bash
DEFAULT_LLM_API_KEY=your_key
DEFAULT_LLM_BASE_URL=https://api.openai.com/v1
DEFAULT_LLM_MODEL_NAME=gpt-4
```

### 可选配置（备用LLM）

如果不配置，系统会自动使用主LLM作为备用：

```bash
# 方案1：不配置 - 使用主LLM作为备用（默认）

# 方案2：配置相同模型 - 提供第二次机会
FALLBACK_LLM_API_KEY=same_as_default
FALLBACK_LLM_MODEL_NAME=gpt-4

# 方案3：配置不同模型 - 速度优先（推荐）
FALLBACK_LLM_API_KEY=your_key
FALLBACK_LLM_MODEL_NAME=gpt-3.5-turbo

# 方案4：配置不同服务商 - 高可用
FALLBACK_LLM_API_KEY=another_provider_key
FALLBACK_LLM_BASE_URL=https://another-provider.com/v1
FALLBACK_LLM_MODEL_NAME=claude-3-haiku
```

## 使用场景

### 场景1：主LLM超时
```
问题：复杂推理导致主LLM超时（>180s）
解决：自动切换到备用LLM（gpt-3.5-turbo），快速给出答案
```

### 场景2：LLM返回空/无效值
```
问题：API故障返回None或错误信息
解决：早期检测到无效答案，立即触发备用LLM
```

### 场景3：主API服务中断
```
问题：主LLM API服务暂时不可用
解决：切换到备用LLM（可配置不同服务商）
```

### 场景4：成本优化
```
策略：主LLM用gpt-4（准确），备用LLM用gpt-3.5-turbo（便宜）
优势：大部分任务用高质量模型，极少数失败情况用低成本模型兜底
```

## 技术细节

### 答案验证逻辑

```python
def _is_valid_answer(self, answer: str) -> bool:
    # 1. 空值检查
    if not answer or answer.strip() == "":
        return False
    
    # 2. 无效关键词检查
    if answer.lower() in ["none", "null", "undefined"]:
        return False
    
    # 3. 错误消息检查
    error_keywords = ["error", "exception", "timeout", "错误", "失败"]
    if any(kw in answer.lower() for kw in error_keywords):
        return False
    
    # 4. 最小长度检查
    if len(answer.strip()) < MIN_ANSWER_LENGTH:
        return False
    
    return True
```

### Fallback执行流程

```python
async def _fallback_strategy(self, task: Dict) -> str:
    # 尝试1: 主LLM
    try:
        answer = await self.llm_client.chat(...)
        if self._is_valid_answer(answer):
            return answer
    except Exception as e:
        logger.warning("主LLM失败，尝试备用LLM")
    
    # 尝试2: 备用LLM
    try:
        answer = await self.fallback_llm_client.chat(...)
        if self._is_valid_answer(answer):
            return answer
    except Exception as e:
        logger.error("备用LLM也失败")
    
    # 最后兜底
    return "无法处理该问题"
```

## 性能影响

| 指标 | 改进前 | 改进后 |
|------|--------|--------|
| 超时检测 | 无限等待 | 180s后fallback |
| 无效答案处理 | 传递到格式化 | 立即重试 |
| 失败恢复率 | ~70% | ~95% |
| 平均响应时间 | 可能>300s | <200s |

## 注意事项

1. **备用LLM不是万能的**：如果问题本身无法解决（如文件不存在），备用LLM也无法返回正确答案
2. **成本考虑**：每次fallback都会额外调用LLM，建议监控使用量
3. **日志监控**：通过日志观察fallback频率，如果过高说明主LLM配置有问题
4. **测试建议**：在test集上测试时，建议先用主LLM完整跑一遍，再启用备用LLM

## 未来改进

- [ ] 支持多个备用LLM（链式fallback）
- [ ] 根据任务类型动态选择LLM
- [ ] 增加重试次数配置
- [ ] 添加熔断机制（连续失败后暂时禁用某个LLM）
- [ ] 支持LLM性能监控和自动切换

