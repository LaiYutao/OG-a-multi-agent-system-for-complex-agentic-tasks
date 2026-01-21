"""
增强版Orchestrator
包含完整的Planning（规划）和Supervision（监督）功能
"""
import os
import re
import asyncio
from typing import Dict, Optional, Tuple, List
import logging
from openai import OpenAI

from oxygent import MAS, oxy, Config
from config import CompetitionConfig
from processors.result_formatter import ResultFormatter

logger = logging.getLogger(__name__)


class EnhancedTaskOrchestrator:
    """
    增强版任务总控制器
    实现完整的 Planning → Execution → Supervision → Refinement 流程
    """
    
    def __init__(self, mas: MAS, is_test: bool = False):
        """
        初始化Enhanced Orchestrator
        
        Args:
            mas: MAS实例
            is_test: 是否是测试模式（决定文件目录）
        """
        self.mas = mas
        self.is_test = is_test
        self.formatter = None
        self.max_rework_count = CompetitionConfig.MAX_REWORK_COUNT
        
        # 初始化LLM客户端
        try:
            self.llm_client = OpenAI(
                api_key=CompetitionConfig.DEFAULT_LLM_API_KEY,
                base_url=CompetitionConfig.DEFAULT_LLM_BASE_URL
            )
            self.formatter = ResultFormatter(self.llm_client)
        except Exception as e:
            logger.warning(f"LLM客户端初始化失败: {e}")
            self.llm_client = None
            self.formatter = ResultFormatter()
    
    async def process_task(self, task: Dict) -> str:
        """
        处理单个任务 - 完整的闭环流程
        
        流程:
        1. Planning: 制定执行计划
        2. Execution: 执行计划
        3. Supervision: 审计结果
        4. Refinement: 如果不通过，返工
        5. Formatting: 格式化最终答案
        
        Args:
            task: 任务字典
            
        Returns:
            格式化后的答案
        """
        task_id = task.get("task_id", "unknown")
        query = task.get("query", "")
        level = str(task.get("level", ""))
        
        logger.info(f"========== 开始处理任务 {task_id} ==========")
        
        # 🚀 快速通道：Level3任务直接用常识回答（节省token）
        if level == "3":
            logger.info(f"⚡ 检测到Level3任务，使用常识快速回答模式（节省token）")
            return await self._generate_common_sense_answer(query, level)
        
        # 初始化执行上下文
        execution_context = {
            "task": task,
            "rework_count": 0,
            "execution_history": [],
            "current_plan": None,
            "audit_feedback": None,
            "is_continuing": False,  # 是否是继续执行（而非重新规划）
            "last_trace_id": None,  # OxyGent的trace_id，用于多轮对话上下文传递
            "continue_count": 0,  # 连续"继续执行"的次数
            "max_continue_count": 3  # 最大连续"继续"次数（防止无限循环）
        }
        
        try:
            # 主循环：Planning → Execution → Supervision → (可能的)Refinement
            while execution_context["rework_count"] <= self.max_rework_count:
                
                # 阶段1: Planning（规划）
                # 如果是继续执行，跳过重新规划
                if execution_context["is_continuing"]:
                    logger.info("🔄 继续执行当前任务，跳过重新规划（保持上下文连续性）")
                    plan = execution_context["current_plan"]  # 使用之前的计划
                else:
                    plan = await self._create_execution_plan(execution_context)
                    execution_context["current_plan"] = plan
                    logger.info(f"📋 执行计划已制定:\n{plan}")
                
                # 🚀 检查规划阶段的可行性评估
                if "USE_COMMON_SENSE" in plan:
                    logger.info(f"🎬 规划判断：任务需要访问在线视频，切换到常识快速回答模式（节省token）")
                    return await self._generate_common_sense_answer(query, level)
                
                # 阶段2: Execution（执行）
                result = await self._execute_plan(plan, execution_context)
                logger.info(f"✅ 执行完成，初步结果: {result[:100]}...")
                
                # 记录执行历史
                execution_context["execution_history"].append({
                    "attempt": execution_context["rework_count"] + 1,
                    "plan": plan,
                    "result": result
                })
                
                # 阶段3: Supervision（监督审计）
                # 先判断是否是最终答案
                is_final = await self._is_final_answer(query, result)
                
                if not is_final:
                    # 还在执行过程中，不是最终答案
                    execution_context["continue_count"] += 1
                    
                    # 检查是否超过最大继续次数
                    if execution_context["continue_count"] > execution_context["max_continue_count"]:
                        logger.warning(
                            f"⚠️ 已连续继续执行{execution_context['continue_count']}次，"
                            f"可能陷入循环。强制进入审计环节。"
                        )
                        # 强制当作最终答案处理
                        is_final = True
                        # 继续下面的严格审计流程
                    else:
                        logger.info(f"⏳ 检测到执行过程中的中间状态，继续执行（第{execution_context['continue_count']}次，跳过严格审计）")
                        # 只做简单的致命错误检查
                        fatal_check = self._check_fatal_errors(result)
                        if fatal_check["has_fatal_error"]:
                            logger.warning(f"⚠️ 检测到致命错误: {fatal_check['error_type']}")
                            execution_context["rework_count"] += 1
                            execution_context["audit_feedback"] = f"致命错误: {fatal_check['error_type']}"
                            execution_context["is_continuing"] = False  # 需要重新规划
                            execution_context["continue_count"] = 0  # 重置继续计数
                            
                            if execution_context["rework_count"] > self.max_rework_count:
                                logger.warning("已达到最大返工次数，使用当前结果")
                                formatted_answer = self.formatter.format_answer(query, result)
                                return formatted_answer
                            continue  # 重新规划
                        else:
                            # 没有致命错误，标记为继续执行（不重新规划）
                            logger.info("✓ 无致命错误，继续执行（保持上下文）")
                            execution_context["is_continuing"] = True
                            continue
                
                # 是最终答案或强制进入审计
                logger.info("📋 检测到最终答案，进行严格审计")
                audit_result = await self._supervise_execution(
                    task, plan, result, execution_context
                )
                
                if audit_result["status"] == "ACCEPT":
                    logger.info("✓ 审计通过")
                    # 阶段4: Formatting（格式化）
                    formatted_answer = self.formatter.format_answer(query, result)
                    logger.info(f"========== 任务 {task_id} 完成 ==========")
                    return formatted_answer
                
                else:
                    # 审计不通过，准备返工
                    execution_context["rework_count"] += 1
                    execution_context["audit_feedback"] = audit_result["feedback"]
                    execution_context["is_continuing"] = False  # 重新规划
                    execution_context["continue_count"] = 0  # 重置继续计数
                    
                    logger.warning(
                        f"✗ 审计不通过 (第{execution_context['rework_count']}次)\n"
                        f"反馈: {audit_result['feedback']}"
                    )
                    
                    if execution_context["rework_count"] > self.max_rework_count:
                        logger.warning("已达到最大返工次数，使用当前结果")
                        formatted_answer = self.formatter.format_answer(query, result)
                        return formatted_answer
                    
                    # 继续下一轮循环（重新规划和执行）
            
            # 如果所有尝试都失败，使用最后一次的结果
            last_result = execution_context["execution_history"][-1]["result"]
            formatted_answer = self.formatter.format_answer(query, last_result)
            return formatted_answer
            
        except Exception as e:
            logger.error(f"处理任务失败: {e}", exc_info=True)
            # 兜底策略
            fallback_answer = await self._fallback_strategy(task)
            formatted_answer = self.formatter.format_answer(query, fallback_answer)
            return formatted_answer
    
    async def _create_execution_plan(self, context: Dict) -> str:
            """
            阶段1: 创建执行计划 (已实现方案二：智能返工)
            使用LLM分析任务并制定详细的执行计划。
            如果处于返工阶段，则生成修正计划而非从头开始。
            
            Args:
                context: 执行上下文
                
            Returns:
                执行计划（文本描述）
            """
            task = context["task"]
            query = task.get("query", "")
            file_name = task.get("file_name", "")
            level = task.get("level", "")
            audit_feedback = context.get("audit_feedback") # 获取审计反馈
            
            # <<< 关键改动：根据是否存在审计反馈，选择不同的提示词逻辑 >>>
            if audit_feedback:
                # --- 返工逻辑：生成修正计划 ---
                logger.info("♻️ 检测到审计反馈，进入计划修正模式")
                
                # 获取上一次的执行上下文
                last_attempt = context["execution_history"][-1]
                last_plan = last_attempt.get("plan", "无")
                last_result = last_attempt.get("result", "无")

                planning_prompt = f"""你是一个任务修正专家。上一次的执行尝试因为以下原因失败了，请你分析问题并提供一个修正后的、可以继续执行的新计划。

    【任务信息】
    - 原始问题: {query}

    【上一次执行的回顾】
    1.  **上一次的计划**:
        ```    {last_plan}
        ```
    2.  **上一次的执行结果** (导致了失败):
        ```
        {last_result}
        ```
    3.  **审计反馈 (失败原因)**:
        {audit_feedback}

    【你的任务】
    请仔细分析审计反馈指出的问题，并制定一个**简短、清晰的修正步骤**来解决它。
    - **不要**从头重复整个计划。
    - **专注于**解决反馈中提到的具体错误。
    - 给出接下来应该执行的**1-2个关键步骤**。

    例如：如果反馈是“没有访问链接”，那么你的修正计划就应该是“访问之前搜索到的第二个链接并提取信息”。

    请输出你的修正计划："""

            else:
                # --- 初始规划逻辑：保持原有逻辑不变 ---
                
                # 获取文件完整路径
                file_info = "无"
                if file_name:
                    files_dir = CompetitionConfig.get_files_dir(self.is_test)
                    if isinstance(file_name, str) and file_name.startswith('['):
                        import ast
                        try: file_name = ast.literal_eval(file_name)
                        except: pass
                    
                    files = file_name if isinstance(file_name, list) else [file_name]
                    
                    if len(files) == 1:
                        full_path = f"{files_dir}/{files[0]}"
                        file_info = f"{files[0]} (完整路径: {full_path})"
                    else:
                        file_info = f"{', '.join(files)} (目录: {files_dir})"
                
                # 构建初始规划提示
                planning_prompt = f"""你是一个任务规划专家。请为以下任务制定详细的执行计划。

    任务信息:
    - 问题: {query}
    - 难度等级: {level}
    - 相关文件: {file_info}

    可用资源:
    1. file_agent: 处理PDF、图片、视频、音频、Office文档
    2. web_agent: 网络搜索、网页浏览、信息提取、京东网站查询
    - query_jd_website: 查询京东公司官网（京东金融/京东科技/京东物流等，无需搜索）
    - list_jd_companies: 列出所有京东子公司
    - browse_web: 提取网页文本内容
    - analyze_webpage_with_vision: 截图+多模态AI分析（适用于图片文字、图标等）
    3. code_agent: 编程计算、逻辑推理、数学运算
    4. 直接回答: 如果是常识问答

    【第一步：可行性评估】
    ⚠️ 如果任务需要访问**在线视频网站观看视频**或**特定影视节目内容**，请直接输出：
    "USE_COMMON_SENSE: 需要访问在线视频，无法实际执行"

    【重要提示】
    1. 如果问题涉及京东相关公司（京东金融、京东科技、京东物流等）：
    - ✅ 优先使用 query_jd_website 工具，直接获取官网，无需搜索
    - ❌ 不要搜索引擎查找，避免找错网站
    
    2. 如果问题涉及网页的"板块"、"栏目"、"图标"、"按钮"等视觉元素，
    这些内容通常以图片形式展示，需要使用 analyze_webpage_with_vision 工具进行多模态分析
    
    3. 网络搜索的最佳实践：
    - ❌ 不要一次性搜索过多关键词
    - ✅ 分步骤：先搜"公司名 官网"找到官网 → 再访问官网的"关于我们"页面
    
    4. 注意区分名称相似的网站：
    例如：京东科技 ≠ 京东金融 ≠ 京东健康。这些是不同的公司，各有自己的官网。

    请制定一个详细的执行计划，包括:
    1. 问题分析: 这个问题的核心是什么？
    2. 策略选择: 应该使用哪种方法？为什么？
    3. 执行步骤: 具体的操作步骤（3-5步）
    4. 预期结果: 期望得到什么样的答案？

    【注意】常见误区：
    - "用英文逗号间隔" 只是指用逗号`,`而不是`，`，内容不要翻译成英文！

    请以清晰、结构化的方式输出计划。"""

            # <<< 后续的LLM调用逻辑保持不变 >>>
            try:
                if not self.llm_client:
                    return self._create_simple_plan(task)
                
                response = self.llm_client.chat.completions.create(
                    model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                    messages=[
                        {"role": "system", "content": "你是一个专业的任务规划专家，擅长分析问题并制定最优执行策略。"},
                        {"role": "user", "content": planning_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=1000
                )
                
                plan = response.choices[0].message.content.strip()
                return plan
                
            except Exception as e:
                logger.error(f"创建执行计划失败: {e}")
                return self._create_simple_plan(task)
    
    def _create_simple_plan(self, task: Dict) -> str:
        """创建简单的执行计划（备用方案）"""
        query = task.get("query", "")
        file_name = task.get("file_name", "")
        
        if file_name:
            return f"计划: 使用file_agent处理文件 {file_name}，然后回答问题"
        elif "http" in query:
            return "计划: 使用web_agent访问URL并提取信息"
        else:
            return "计划: 分析问题并选择合适的agent执行"
    
    async def _execute_plan(self, plan: str, context: Dict) -> str:
        """
        阶段2: 执行计划
        根据计划调用master_agent执行任务
        
        Args:
            plan: 执行计划
            context: 执行上下文
            
        Returns:
            执行结果
        """
        task = context["task"]
        query = task.get("query", "")
        file_name = task.get("file_name", "")
        
        # 🔄 如果是继续执行，使用简化的提示（避免Agent重新规划）
        if context.get("is_continuing"):
            # 获取上一次的执行结果，提供上下文
            last_result = ""
            if context["execution_history"]:
                last_result = context["execution_history"][-1].get("result", "")[:200]  # 最近200字符
            
            execution_parts = [
                "请继续完成之前的任务，给出最终答案。",
                f"\n原始问题: {query}",
                f"\n上一步结果: {last_result}" if last_result else "",
                "\n【重要】不要重新规划，基于上述进展继续推进，给出最终答案。"
            ]
            # 过滤空字符串
            execution_parts = [p for p in execution_parts if p]
        else:
            # 构建执行提示（包含计划和文件路径）
            execution_parts = [f"执行计划:\n{plan}"]
            
            # 添加文件路径信息
            if file_name:
                files_dir = CompetitionConfig.get_files_dir(self.is_test)
                
                # 处理文件名
                if isinstance(file_name, str) and file_name.startswith('['):
                    import ast
                    try:
                        file_name = ast.literal_eval(file_name)
                    except:
                        pass
                
                if isinstance(file_name, list):
                    files = file_name
                else:
                    files = [file_name]
                
                if len(files) == 1:
                    full_path = f"{files_dir}/{files[0]}"
                    execution_parts.append(f"\n[重要] 文件完整路径: {full_path}")
                else:
                    execution_parts.append(f"\n[重要] 文件所在目录: {files_dir}")
            
            execution_parts.append(f"\n原始问题: {query}")
            execution_parts.append("""
请按照上述计划执行任务，给出最终答案。

【重要】搜索策略提醒：
- 如果需要搜索公司信息，先搜"公司名 官网"，不要一次搜太多关键词
- 找到官网后，访问"关于我们"或"公司介绍"页面

【重要】区分相似网站：
很多公司有多个子品牌/业务线，名称相似但内容不同。
例如：京东科技 ≠ 京东金融 ≠ 京东健康（这些是不同的公司/业务）
搜索时使用完整、准确的名称，访问后确认页面标题是否正确

【重要】回答格式要求：
1. 不要复述问题（如"xxx的xxx是xxx"）
2. 直接给出简洁的最终答案
3. 如果问"哪个文件"，只回答文件名
4. 如果问"多少个"，只回答数字
5. 如果问"是什么"，直接回答核心内容

【格式误区警告】
- "用英文逗号间隔" ≠ 用英文输出！
  ✓ 正确：京东金条,白条,京东小金库  （用逗号`,`，内容是中文）
  ✗ 错误：Jingdong Jintiao,Baitiao  （把内容翻译成英文了）
- "英文逗号"只是指标点符号类型（`,` vs `，`），不是要翻译内容
""")
        
        execution_query = "\n".join(execution_parts)

        try:
            # 构建payload
            payload = {"query": execution_query}
            
            # 🔄 多轮对话支持：如果是继续执行，传递from_trace_id
            if context.get("is_continuing") and context.get("last_trace_id"):
                payload["from_trace_id"] = context["last_trace_id"]
                logger.info(f"🔗 继承对话上下文 (trace_id: {context['last_trace_id'][:8]}...)")
            
            oxy_response = await self.mas.chat_with_agent(payload=payload)
            
            # 保存当前trace_id，供下次继续使用
            if hasattr(oxy_response, 'oxy_request') and oxy_response.oxy_request:
                current_trace_id = oxy_response.oxy_request.current_trace_id
                if current_trace_id:
                    context["last_trace_id"] = current_trace_id
                    logger.debug(f"📝 保存trace_id: {current_trace_id[:8]}...")
            
            if hasattr(oxy_response, 'output'):
                result = oxy_response.output
            elif isinstance(oxy_response, dict):
                result = oxy_response.get('output', str(oxy_response))
            else:
                result = str(oxy_response)
            
            return result
            
        except Exception as e:
            logger.error(f"执行计划失败: {e}")
            raise
    
    def _check_fatal_errors(self, result: str) -> Dict:
        """
        检查执行结果中是否包含致命错误（仅检查真正无法恢复的错误）
        
        致命错误包括：
        1. 系统崩溃、文件不存在等技术错误
        2. 明确的失败消息（如"搜索失败"、"无法访问"）
        3. 程序错误消息（如"Sorry, I seem to have encountered a problem"）
        
        不包括：
        1. 执行过程中的正常引导语（如"请打开链接"）
        2. Agent的思考过程
        3. 中间步骤的描述
        
        Args:
            result: 执行结果文本
            
        Returns:
            {"has_fatal_error": bool, "error_type": str}
        """
        # 致命错误关键词（真正无法恢复的错误）
        fatal_patterns = [
            # 系统级错误
            "系统错误",
            "崩溃",
            "无法连接",
            "网络超时",
            "文件不存在且无法创建",
            "权限拒绝",
            "内存溢出",
            # 程序错误
            "Sorry, I seem to have encountered a problem",
            "encountered a problem",
            "Error executing",
            "Server error",
            "Bad Gateway",
            "500 Internal Server Error",
            "502 Bad Gateway",
            "503 Service Unavailable",
            "504 Gateway Timeout",
            # 中文错误消息
            "出现问题",
            "遇到了问题",
            "发生错误"
        ]
        
        for pattern in fatal_patterns:
            if pattern in result:
                return {"has_fatal_error": True, "error_type": pattern}
        
        # 没有致命错误
        return {"has_fatal_error": False, "error_type": ""}
    
    async def _is_final_answer(self, query: str, agent_response: str) -> bool:
            """
            判断Agent的回复是否是最终答案，而不是中间步骤或问题。
            """
            # 规则1：明显的错误信息，不是最终答案
            error_indicators = [
                "失败", "错误", "异常", 
                "Sorry", "抱歉", "encountered a problem",
                "Error executing", "Server error", "Bad Gateway"
            ]
            if any(indicator in agent_response for indicator in error_indicators):
                return False
            
            # 规则2：明显的问句或指令，不是答案
            asking_patterns = ["请问", "请确认", "我应该", "下一步", "是否需要", "好的，我将", "让我", "我来", "我先"]
            if any(pattern in agent_response for pattern in asking_patterns):
                return False
            
            # 规则3：如果包含明确的动作词，可能是中间步骤
            action_patterns = ["正在", "开始", "准备", "即将", "尝试"]
            if any(pattern in agent_response for pattern in action_patterns):
                return False

            try:
                if not self.llm_client:
                    # 简单的规则：如果没有问句，就认为是最终答案
                    return "?" not in agent_response

                prompt = f"""你是一个机器人行为分析师。请判断以下机器人的回复是"最终答案"还是"中间步骤"。

判断标准：
- **最终答案**（回答YES）：
  * 直接回答了问题，给出具体内容（人名、地名、数字、文件名等）
  * 很短（如"张三"、"5"）的更可能是最终答案
  * 是陈述句，不含疑问、计划、请求
  
- **中间步骤**（回答NO）：
  * 在思考、规划下一步（"我将..."、"让我..."）
  * 向用户提问或请求（"请问"、"是否"）
  * 描述正在做的动作（"正在搜索"、"开始执行"）
  * 只是重复或确认问题，没给出答案

原始问题: "{query}"
机器人回复: "{agent_response}"

请只回答 "YES" (代表是最终答案) 或 "NO" (代表是中间步骤)。
"""
                response = self.llm_client.chat.completions.create(
                    model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0,
                    max_tokens=5
                )
                decision = response.choices[0].message.content.strip().upper()
                is_final = "YES" in decision
                
                # 调试日志
                logger.debug(f"最终答案判断: '{agent_response[:50]}...' → {is_final}")
                return is_final

            except Exception as e:
                logger.warning(f"终结判断器出错: {e}, 默认为非最终答案。")
                return False    


    async def _supervise_execution(
        self, 
        task: Dict, 
        plan: str, 
        result: str,
        context: Dict
    ) -> Dict:
        """
        阶段3: 监督审计
        检查执行结果是否符合预期，是否正确回答了问题
        
        Args:
            task: 原始任务
            plan: 执行计划
            result: 执行结果
            context: 执行上下文
            
        Returns:
            审计结果字典 {"status": "ACCEPT"/"REJECT", "feedback": "..."}
        """
        query = task.get("query", "")
        
        # 构建审计提示
        audit_prompt = f"""你是一个质量审计员。请审查任务执行结果，只REJECT严重错误，不要过度挑剔。

原始问题:
{query}

执行结果:
{result}

【审计规则 - 只检查以下程序性错误】

1. **禁止询问用户**: 结果是否在问用户问题或要求用户提供信息？
   - 如果包含"请确认"、"请提供"、"您希望"、"是否需要"等 → REJECT
   
2. **完全答非所问**: 结果是否完全没有回答问题？
   - 如果问题问A，结果说的是完全无关的B → REJECT
   - 注意：只要有回答问题，即使不完美也应该ACCEPT

3. **程序错误**: 结果是否是程序错误消息而不是答案？
   - 如果结果是"搜索失败"、"未找到"、"错误"、"Sorry"、"出现问题"等 → REJECT

【重要】不要REJECT的情况：
- ❌ 不要因为"答案不够完整"而REJECT（答案本来就是最简答案，一个词即可）
- ❌ 不要因为"可能有风险"、"需要核实"而REJECT（这是过度挑剔）
- ❌ 不要幻想格式要求（如题目没说要英文，就不要要求英文）
- ❌ 不要因为顺序、格式细节而REJECT（只要答对了就行）
- ❌ **不要做事实判断**（如"智狼服装仓"是否属于京东物流，这是事实问题，不是程序问题）

请以JSON格式输出:
{{
    "status": "ACCEPT" 或 "REJECT",
    "feedback": "如果REJECT，说明是哪个严重错误"
}}

只输出JSON。"""

        try:
            if not self.llm_client:
                # 如果没有LLM，使用简单规则审计
                return self._simple_audit(query, result)
            
            response = self.llm_client.chat.completions.create(
                model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个严格、公正的审计员。"},
                    {"role": "user", "content": audit_prompt}
                ],
                temperature=0.1,
                max_tokens=500
            )
            
            audit_text = response.choices[0].message.content.strip()
            
            # 解析JSON
            import json
            # 提取JSON（可能包含在```json```中）
            json_match = re.search(r'\{.*\}', audit_text, re.DOTALL)
            if json_match:
                audit_result = json.loads(json_match.group())
            else:
                audit_result = {"status": "ACCEPT", "feedback": ""}
            
            return audit_result
            
        except Exception as e:
            logger.error(f"审计失败: {e}")
            # 审计失败时，默认接受（避免阻塞）
            return {"status": "ACCEPT", "feedback": ""}

    
    def _simple_audit(self, query: str, result: str) -> Dict:
        """简单的审计规则（备用方案）- 只检查严重错误"""
        # 检查1: 结果为空
        if not result or not result.strip():
            return {
                "status": "REJECT",
                "feedback": "结果为空，请重新执行"
            }
        
        # 检查2: 是否在问用户（严重错误）
        asking_patterns = [
            "请确认", "请提供", "请告知", "您希望", "是否需要",
            "请问", "请说明", "您想", "是否要", "需要我",
            "是否希望", "你是否", "您是否"
        ]
        for pattern in asking_patterns:
            if pattern in result:
                return {
                    "status": "REJECT",
                    "feedback": f"严重错误：检测到询问用户 '{pattern}'。系统应自主给出答案，不能问用户"
                }
        
        # 检查3: 是否是错误消息
        error_patterns = [
            "搜索失败", "未找到", "错误:", "Error", "访问失败",
            "Sorry", "抱歉", "出现问题", "encountered a problem",
            "try again", "请重试"
        ]
        if any(pattern in result for pattern in error_patterns):
            return {
                "status": "REJECT",
                "feedback": "结果是错误消息而非答案，请重试"
            }
        
        # 其他情况都通过（不要过度挑剔）
        return {"status": "ACCEPT", "feedback": ""}
    
    async def _fallback_strategy(self, task: Dict) -> str:
        """兜底策略"""
        logger.warning(f"启用兜底策略处理任务 {task.get('task_id')}")
        
        if not self.llm_client:
            return "无法处理该任务"
        
        try:
            query = task.get("query", "")
            
            response = self.llm_client.chat.completions.create(
                model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个知识渊博的助手。"},
                    {"role": "user", "content": f"请直接回答: {query}"}
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"兜底策略失败: {e}")
            return ""
    
    async def _generate_common_sense_answer(self, query: str, level: str) -> str:
        """
        使用LLM生成常识性答案（不执行复杂工具）
        
        这个方法直接调用LLM，让它基于常识和知识给出合理答案，
        不执行文件读取、网页访问等复杂操作。
        
        Args:
            query: 任务查询
            level: 任务难度等级
            
        Returns:
            常识性答案
        """
        try:
            if not self.llm_client:
                return "无法回答"
            
            prompt = f"""你是一个智能助手。请基于常识和知识回答以下问题。

【问题】
{query}

【回答要求 - 极其重要】
1. **只输出最简答案**，例如：
   - 问"是谁" → 只输出人名，如"张三"
   - 问"是什么" → 只输出事物名称，如"红色"
   - 问"有几个" → 只输出数字，如"5"
   - 问"哪个文件" → 只输出文件名，如"config.yml"

2. **禁止事项**：
   - ❌ 不要完整句子（如"答案是..."）
   - ❌ 不要解释过程
   - ❌ 不要说"可能是"、"大概是"
   - ❌ 不要重复问题中的词

3. 如果问题要求特定格式（如"用英文逗号间隔"），严格遵守

【最终答案】（只输出核心答案，1-5个词）"""

            response = self.llm_client.chat.completions.create(
                model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=500,
                timeout=30
            )
            
            answer = response.choices[0].message.content.strip()
            logger.info(f"💡 常识回答生成: {answer[:100]}...")
            
            # 常识回答已经是最简答案，只做基本清理，不需要LLM提取
            if self.formatter:
                # 只做最终清理（去除多余空格、引号等），跳过LLM提取
                cleaned = self.formatter._final_cleanup(answer)
                logger.info(f"✅ 常识回答（已清理）: {cleaned}")
                return cleaned
            
            return answer
            
        except Exception as e:
            logger.error(f"常识回答生成失败: {e}")
            return "无法回答"


# 保持原有的create_oxy_space函数不变
def create_oxy_space():
    """创建OxyGent空间配置"""
    from tools.multimodal_tools import multimodal_tools
    from tools.web_tools import web_tools
    from tools.knowledge_tools import knowledge_hub
    from tools.enhanced_python_tools import enhanced_python_tools
    from oxygent import preset_tools
    
    oxy_space = [
        # LLM配置
        oxy.HttpLLM(
            name="default_llm",
            api_key=CompetitionConfig.DEFAULT_LLM_API_KEY,
            base_url=CompetitionConfig.DEFAULT_LLM_BASE_URL,
            model_name=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
        ),
        
        # 工具
        knowledge_hub,  
        multimodal_tools,
        web_tools,
        enhanced_python_tools,  # 使用增强版Python工具（能捕获print输出）
        preset_tools.shell_tools,
        preset_tools.file_tools,
        preset_tools.math_tools,
        
        # 文件专家Agent
        oxy.ReActAgent(
            name="file_agent",
            desc="专门处理文件相关任务",
            tools=["multimodal_tools", "file_tools"],
            llm_model="default_llm",
        ),
        
        # 网络专家Agent
        oxy.ReActAgent(
            name="web_agent",
            desc="专门处理网络相关任务，包括网页浏览、搜索和京东网站查询",
            tools=["knowledge_hub", "web_tools"],  # 添加知识库
            llm_model="default_llm",
            prompt="""你是一个网络信息检索专家。

【核心规则1：何时使用京东知识库】
**仅当需要访问京东相关公司官网时**，才使用 `query_jd_website`：
- 任务明确要求访问官网、查看官网内容（或者github仓库）
- 需要查看官网上的板块、页面、功能模块等
- 需要获取官网URL进行后续操作

**以下情况应直接使用搜索引擎**，不要用知识库：
- 查询新闻、事件、报道（如"京东科技发布了什么"，"什么项目获奖了"）
- 查询产品、服务的具体信息
- 查询历史、时间线、发展历程
- 查询公开资料、文档、开源项目
- 任何不能在官网主页直接找到的问题

【核心规则2：图片/视觉内容必须使用 vision 工具】
以下情况**必须使用 analyze_webpage_with_vision**：
- 需要识别网页上的图片、图标、按钮上的文字
- 需要识别板块、模块、栏目的名称（可能是图片形式）
- 需要识别视觉元素、布局、颜色等
- 任务明确提到"板块"、"模块"、"栏目"、"图标"等视觉元素
- 使用 browse_web 无法获取完整信息时

**不要用 browse_web 替代 analyze_webpage_with_vision**！
browse_web 只能提取文字，看不到图片上的内容！

【工具调用格式】必须使用 JSON 格式：
```json
{
    "think": "你的思考过程",
    "tool_name": "工具名称",
    "arguments": {
        "参数名": "参数值"
    }
}
```

【示例 1：查询京东科技官网】
```json
{
    "think": "问题涉及京东科技，优先使用知识库工具",
    "tool_name": "query_jd_website",
    "arguments": {
        "company_name": "京东科技"
    }
}
```

【示例 2：识别网页板块（必须用 vision）】
```json
{
    "think": "需要识别网页上的板块名称，这些可能是图片形式，必须用 vision 工具",
    "tool_name": "analyze_webpage_with_vision",
    "arguments": {
        "url": "网页URL",
        "question": "识别首页展示的板块/模块名称"
    }
}
```

【示例 3：普通文字提取】
```json
{
    "think": "只需要提取纯文字内容，用 browse_web",
    "tool_name": "browse_web",
    "arguments": {
        "url": "https://example.com"
    }
}
```

【执行流程】
1. 分析任务类型：
   - 需要访问京东官网 → 用 query_jd_website 获取URL
   - 查询信息/新闻/资料 → 直接用 search_web
2. 获取URL后判断：
   - 需要识别图片/视觉元素（板块、图标等） → 用 analyze_webpage_with_vision
   - 只需要文字内容 → 用 browse_web
3. 整理并给出精确答案

${additional_prompt}""",
        ),
        
        # 代码专家Agent
        oxy.ReActAgent(
            name="code_agent",
            desc="专门处理计算、编程和逻辑推理任务",
            tools=["enhanced_python_tools", "shell_tools", "math_tools", "file_tools"],
            llm_model="default_llm",
            prompt="""你是代码执行专家。当收到代码或命令时，立即使用工具执行。

【工具调用格式 - 关键！】
```json
{
    "tool_name": "工具名称",
    "arguments": {...}
}
```
注意：必须使用 "tool_name"（不是 "name"）

【可用工具】
- run_python_code_with_output：执行Python代码（会捕获print输出）
- run_shell_command：执行shell命令
- calculate_expression：计算数学表达式

【示例】
收到：执行Python代码打印结果
正确回复：
```json
{"tool_name": "run_python_code_with_output", "arguments": {"code": "print(2+2)"}}
```

❌ 禁止：分析代码逻辑而不执行
❌ 禁止：预测结果
✅ 必须：真正执行并返回结果

${additional_prompt}""",
        ),
        
        # 主控Agent
        oxy.ReActAgent(
            is_master=True,
            name="master_agent",
            desc="主控智能体，负责协调其他专家Agent完成任务",
            sub_agents=["file_agent", "web_agent", "code_agent"],
            llm_model="default_llm",
        ),
    ]
    
    return oxy_space

