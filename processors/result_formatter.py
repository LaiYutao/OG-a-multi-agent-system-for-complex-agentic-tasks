"""
结果格式化器
负责将答案格式化为符合题目要求的格式
"""
import re
from typing import Optional
import logging
from openai import OpenAI

logger = logging.getLogger(__name__)


class ResultFormatter:
    """结果格式化器"""
    
    def __init__(self, llm_client: Optional[OpenAI] = None):
        """
        初始化格式化器
        
        Args:
            llm_client: OpenAI客户端，用于LLM辅助格式化
        """
        self.llm_client = llm_client
    
    def format_answer(self, query: str, raw_answer: str) -> str:
        """
        格式化答案，使其符合query中的格式要求
        
        策略：
        1. 优先使用LLM智能提取（理解语义，根据题型自动判断）
        2. 规则作为辅助（LLM失败时的fallback）
        
        Args:
            query: 原始问题
            raw_answer: 原始答案（可能包含思考过程）
            
        Returns:
            格式化后的答案
        """
        if not raw_answer or not raw_answer.strip():
            logger.warning(f"原始答案为空，无法格式化")
            return ""
        
        
        # 优先使用LLM智能提取
        if self.llm_client:
            try:
                logger.info("使用LLM智能提取最终答案")
                llm_extracted = self._llm_extract_final_answer(query, raw_answer)
                if llm_extracted and llm_extracted.strip():
                    logger.info(f"LLM提取成功: {llm_extracted[:50]}")
                    # LLM提取后再做最后的清理
                    return self._final_cleanup(llm_extracted)
                else:
                    logger.warning("LLM提取失败或返回空，使用规则提取")
            except Exception as e:
                logger.warning(f"LLM提取出错: {e}，使用规则提取")
        
        # Fallback: 使用规则提取
        logger.info("使用规则提取最终答案")
        
        # 提取格式要求
        format_requirements = self._extract_format_requirements(query)
        
        # 第一步：从包含思考过程的答案中提取最终答案
        extracted_answer = self._extract_final_answer(raw_answer)
        
        # 应用格式规则
        formatted_answer = extracted_answer.strip()
        
        # 1. 数字格式要求
        if format_requirements.get("数字"):
            formatted_answer = self._extract_number(formatted_answer)
        
        # 2. 小写要求
        if format_requirements.get("小写"):
            formatted_answer = formatted_answer.lower()
        
        # 3. 大写要求
        if format_requirements.get("大写"):
            formatted_answer = formatted_answer.upper()
        
        # 4. 使用LLM进行精细格式化
        if self.llm_client and format_requirements:
            formatted_answer = self._llm_format(query, formatted_answer, format_requirements)
        
        # 最后清理
        return self._final_cleanup(formatted_answer)
    
    def _extract_format_requirements(self, query: str) -> dict:
        """
        从query中提取格式要求
        
        Args:
            query: 问题文本
            
        Returns:
            格式要求字典
        """
        requirements = {}
        
        # 检查显式数字要求
        if re.search(r"(仅|只|直接)?\s*(输出|回答)?\s*(数值|数字|阿拉伯数字)", query):
            requirements["数字"] = True
            logger.info("检测到显式数字要求")
        
        # 自动检测数量询问（需要几、多少、几个等）- 默认提取数字
        quantity_patterns = [
            r'需要几', r'需要多少', r'几只', r'几个', r'几种', r'几次', r'几天', r'几年', r'几月', r'几人',
            r'多少只', r'多少个', r'多少种', r'多少次', r'多少天', r'多少年', r'多少人',
            r'有几', r'共几', r'最少.*?只', r'最多.*?只', r'最少.*?个', r'最多.*?个',
            r'how many', r'how much', r'minimum.*?number', r'maximum.*?number',
            r'几段', r'多少段', r'几块', r'多少块', r'几份', r'多少份', r'几处', r'多少处',
            r'最少需要', r'最多需要', r'至少需要', r'至多需要',
        ]
        if any(re.search(pattern, query, re.IGNORECASE) for pattern in quantity_patterns):
            logger.info(f"检测到数量询问，自动启用数字提取模式")
            requirements["数字"] = True
        
        # 检查小写要求
        if re.search(r"(用)?小写(英文)?(回答)?", query):
            requirements["小写"] = True
        
        # 检查大写要求
        if re.search(r"(用)?大写(英文)?(回答)?", query):
            requirements["大写"] = True
        
        # 检查原文要求
        if re.search(r"(用)?原文(回答)?", query):
            requirements["原文"] = True
        
        # 检查逗号分隔要求
        if re.search(r"(用)?英文逗号(间隔|分隔)", query):
            requirements["逗号分隔"] = True
        
        # 检查格式示例
        format_match = re.search(r"格式(类似|为|如同|例如)[：:]\s*(.+?)([。，,\n]|$)", query)
        if format_match:
            requirements["格式示例"] = format_match.group(2).strip()
        
        return requirements
    
    def _extract_final_answer(self, text: str) -> str:
        """
        从包含思考过程的答案中提取最终答案
        
        支持的格式：
        - 【最终答案】xxx
        - 【答案】xxx
        - 最终答案是: xxx
        - 答案是: xxx
        - 最少需要xxx
        - 或者直接返回原文（如果没有特殊标记）
        
        Args:
            text: 可能包含思考过程的完整文本
            
        Returns:
            提取的最终答案
        """
        # 模式1: 【最终答案】或【答案】
        pattern1 = r'【最终答案】\s*[:：]?\s*(.+?)(?:\n|$)'
        match = re.search(pattern1, text)
        if match:
            logger.info(f"从【最终答案】标记中提取答案")
            return match.group(1).strip()
        
        pattern2 = r'【答案】\s*[:：]?\s*(.+?)(?:\n|$)'
        match = re.search(pattern2, text)
        if match:
            logger.info(f"从【答案】标记中提取答案")
            return match.group(1).strip()
        
        # 模式2: 最终答案是: xxx 或 答案是: xxx
        pattern3 = r'(?:最终)?答案(?:是)?[:：]\s*(.+?)(?:\n|$)'
        match = re.search(pattern3, text)
        if match:
            logger.info(f"从'答案是'模式中提取答案")
            return match.group(1).strip()
        
        # 模式3: Final Answer: xxx 或 Answer: xxx
        pattern4 = r'(?:Final\s+)?Answer\s*[:：]\s*(.+?)(?:\n|$)'
        match = re.search(pattern4, text, re.IGNORECASE)
        if match:
            logger.info(f"从'Answer:'模式中提取答案")
            return match.group(1).strip()
        
        # 模式4: 在整个文本中寻找数量答案（优先级最高）
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # 检测是否包含数量答案的模式："X 个"、"X只"、"X个文件"等
        quantity_patterns = [
            r'(\d+)\s*个(?:文件)?(?:\s|$|，|。)',  # "5 个" 或 "5个文件"
            r'(\d+)\s*只(?:\s|$|，|。)',           # "5 只"
            r'(\d+)\s*种(?:\s|$|，|。)',           # "5 种"
            r'(\d+)\s*次(?:\s|$|，|。)',           # "5 次"
            r'数量[：:]\s*(\d+)',                  # "数量：5"
            r'共[：:]\s*(\d+)',                    # "共：5"
        ]
        
        for line in lines:
            # 跳过明显的问题句
            if any(marker in line for marker in ['吗？', '呢？', '吗?', '呢?', '需要我', '要不要', '是否']):
                continue
            
            for pattern in quantity_patterns:
                match = re.search(pattern, line)
                if match:
                    number = match.group(1)
                    logger.info(f"从行中提取到数量答案: {line} -> {number}")
                    return number
        
        # 模式5: 识别包含数量答案的第一行（如"最少需要5只兔子"）
        if len(lines) >= 1:
            first_line = lines[0]
            # 检查第一行是否包含数量答案关键词
            quantity_answer_keywords = [
                r'最少需要', r'最多需要', r'至少需要', r'至多需要', r'需要.*?只', r'需要.*?个',
                r'共.*?只', r'共.*?个', r'总共.*?只', r'总共.*?个',
                r'\d+只', r'\d+个', r'\d+种', r'\d+次', r'\d+天', r'\d+段', r'\d+块',
            ]
            if any(re.search(keyword, first_line, re.IGNORECASE) for keyword in quantity_answer_keywords):
                logger.info(f"从第一行识别到数量答案: {first_line}")
                return first_line
            
            # 如果第一行很短且包含数字，也可能是答案
            if len(first_line) < 50 and re.search(r'\d+', first_line):
                # 检查是否不是解释性文字或问题句
                if (not any(word in first_line for word in ['分析', '推理', '步骤', '因为', '所以', '思考', '考虑', '假设']) and
                    not any(marker in first_line for marker in ['吗？', '呢？', '吗?', '呢?'])):
                    logger.info(f"从第一行识别到简短答案: {first_line}")
                    return first_line
        
        # 模式6: 如果有多行，取最后一个非问题句的非空行
        if len(lines) > 1:
            # 从后往前找第一个合适的答案行
            for line in reversed(lines):
                # 跳过问题句
                if any(marker in line for marker in ['吗？', '呢？', '吗?', '呢?', '需要我', '要不要', '是否']):
                    continue
                
                # 检查是否像是答案（简短、不包含解释性文字）
                if (len(line) < 100 and 
                    not any(word in line for word in ['分析', '推理', '步骤', '因为', '所以']) and
                    not line.startswith('-') and  # 不是列表项
                    not line.startswith('•')):    # 不是列表项
                    logger.info(f"使用非问题句的最后一行作为答案: {line}")
                    return line
        
        # 如果都没匹配，返回原文
        logger.info(f"未找到明确的答案标记，返回原文")
        return text
    
    def _extract_number(self, text: str) -> str:
        """
        从文本中提取数字
        
        Args:
            text: 文本
            
        Returns:
            提取的数字字符串
        """
        # 优先提取与数量相关的数字（如"5只兔子"中的"5"）
        quantity_patterns = [
            r'最少需要\s*(\d+)',
            r'最多需要\s*(\d+)',
            r'至少需要\s*(\d+)',
            r'至多需要\s*(\d+)',
            r'需要\s*(\d+)',
            r'共\s*(\d+)',
            r'总共\s*(\d+)',
            r'(\d+)\s*只',
            r'(\d+)\s*个',
            r'(\d+)\s*种',
            r'(\d+)\s*次',
            r'(\d+)\s*天',
            r'(\d+)\s*段',
            r'(\d+)\s*块',
            r'(\d+)\s*份',
        ]
        
        for pattern in quantity_patterns:
            match = re.search(pattern, text)
            if match:
                logger.info(f"从数量模式中提取数字: {match.group(1)}")
                return match.group(1)
        
        # 如果没有数量模式，尝试提取纯数字（包括小数和负数）
        number_pattern = r"[-+]?\d*\.?\d+"
        matches = re.findall(number_pattern, text)
        
        if matches:
            # 优先返回第一个数字（通常是答案的主要数字）
            logger.info(f"从文本中提取第一个数字: {matches[0]}")
            return matches[0]
        
        logger.warning(f"未能从文本中提取数字，返回原文: {text}")
        return text
    
    def _llm_extract_final_answer(self, query: str, raw_answer: str) -> str:
        """
        使用LLM智能提取最终答案
        
        核心优势：
        - 理解题目类型（数学题、数量题、列举题等）
        - 自动判断应该输出什么格式（数字、文字、列表等）
        - 跳过思考过程，直接提取核心答案
        
        Args:
            query: 原始问题
            raw_answer: 原始答案（可能包含思考过程）
            
        Returns:
            提取的最终答案
        """
        try:
            prompt = f"""你是一个答案提取专家。请从Agent的回答中提取**最简答案**。

**原始问题**：
{query}

**Agent的完整回答**：
{raw_answer}

**【特别注意】**
1. **答案必须来自Agent的回答**，不能从问题中提取！
2. 如果Agent的回答已经很简短（1-3个词），可能本身就是最终答案
3. 优先查找Agent回答中的【最终答案】标记

**核心原则：最简答案 - "问什么答什么"**
- 答案能够**直接填入**问题中"什么"的位置，不要重复题目的词!(比如不要回答说：“品牌：xxx”，而是直接说xxx就行)
- 例如：
  * 问"是什么功能模块" → 答"供应链管理"（不是"供应链管理模块"，否则重复了"模块"）
  * 问"是什么项目" → 答"京东金条"（不是"京东金条项目"，否则重复了"项目"）
  * 问"是什么颜色" → 答"红色"（不是"红色的颜色"）
  * 问"叫什么名字" → 答"张三"（不是"叫张三"、"名字是张三"）
  * 问"有几个" → 答"5"（不是"5个"，否则重复了"个"）
- **不要**完整句子、不要解释、不要前缀后缀

**提取规则**：
1. **"是什么"类问题**：只输出能填入"什么"的部分，不要重复题目的名词作为后缀
   - "是什么功能模块" → "供应链管理"（✗ 不要"供应链管理模块"）
   - "是什么工具" → "Kubernetes"（✗ 不要"Kubernetes工具"）
   - "定位是什么" → "最专注于产业的数字合作伙伴"（✗ 不要"定位是..."）

2. **文件名问题**：只输出文件名本身
   - "启动服务器最简单的方式是运行哪个文件？" → "docker-compose.yml"
   
3. **数量问题**：只输出纯数字
   - "log文件数量" → "5"（✗ 不要"5个"）
   
4. **列举题**：只输出项目名称，用逗号连接
   - "六大产品板块" → "京东金条,白条,京东小金库,基金,保险,更多服务"
   - ✗ 不要加"分别是"、"包括"等前缀
   
5. **格式要求**：严格遵守题目中的格式要求（如"逗号分隔"、"小写"等）
   - 【重要】"用英文逗号间隔" 只是指用`,`而不是`，`，不要把内容翻译成英文！
   - 例如：问题说"用英文逗号间隔" → 答案是"京东金条,白条"（逗号是`,`，内容保持中文）

6. **跳过思考过程**：如果Agent回答中有【最终答案】标记，优先提取该部分

**重要**：只输出最简答案，不要翻译，不要任何额外内容。"""

            from config import CompetitionConfig
            
            response = self.llm_client.chat.completions.create(
                model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个答案提取专家。请严格按照规则提取最终答案，不要添加任何额外内容。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=500,
                timeout=30  # 提取答案应该很快
            )
            
            extracted = response.choices[0].message.content.strip()
            logger.info(f"LLM提取答案: {extracted[:100]}")
            return extracted
            
        except Exception as e:
            logger.error(f"LLM提取失败: {e}")
            return ""
    
    def _llm_format(self, query: str, answer: str, requirements: dict) -> str:
        """
        使用LLM进行格式化（已被_llm_extract_final_answer取代，保留作为backup）
        
        Args:
            query: 原始问题
            answer: 当前答案
            requirements: 格式要求
            
        Returns:
            格式化后的答案
        """
        try:
            requirements_text = ", ".join([f"{k}: {v}" for k, v in requirements.items()])
            
            prompt = f"""请将以下答案格式化为符合问题要求的格式。

问题: {query}

当前答案: {answer}

格式要求: {requirements_text}

请只输出格式化后的答案，不要有任何解释或其他文字。如果要求仅输出数字，就只输出数字。如果要求小写，就全部小写。严格遵守格式要求。"""

            from config import CompetitionConfig
            
            response = self.llm_client.chat.completions.create(
                model=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个专业的答案格式化助手。你的任务是将答案格式化为符合要求的格式，不添加任何额外内容。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=500,
                timeout=30
            )
            
            formatted = response.choices[0].message.content.strip()
            return formatted
            
        except Exception as e:
            logger.warning(f"LLM格式化失败，使用原答案: {e}")
            return answer
    
    def _normalize_whitespace(self, text: str) -> str:
        """
        智能规范化空格，采用简单规则
        
        规则：
        - 如果包含中文字符，移除逗号后的空格
        - 纯英文/代码，保持原样
        
        Args:
            text: 原始文本
            
        Returns:
            规范化后的文本
        """
        if not text:
            return text
        
        # 检测是否包含中文字符
        has_chinese = bool(re.search(r'[\u4e00-\u9fff]', text))
        
        if has_chinese and ',' in text:
            # 包含中文的情况，移除逗号后空格
            # 例如："京东金条, 白条, 京东小金库" -> "京东金条,白条,京东小金库"
            # 例如："苹果(Apple Inc.), 史蒂夫·乔布斯" -> "苹果(Apple Inc.),史蒂夫·乔布斯"
            text = re.sub(r',\s+', ',', text)
            logger.info(f"规范化空格: 检测到中文，移除逗号后空格")
        else:
            # 纯英文/代码，保持原样
            logger.info(f"规范化空格: 纯英文/代码，保持原样")
        
        # 移除多余的连续空格（保留单个空格）
        text = re.sub(r'\s{2,}', ' ', text)
        
        # 移除首尾空格
        text = text.strip()
        
        return text
    
    def _final_cleanup(self, text: str) -> str:
        """
        最后的清理工作
        
        Args:
            text: 待清理的文本
            
        Returns:
            清理后的文本
        """
        text = text.strip()
        
        # 移除常见的前缀
        prefixes_to_remove = ["答案是:", "答案:", "结果是:", "结果:", "答:", "A:", "Answer:", "最终答案：", "最终答案:"]
        for prefix in prefixes_to_remove:
            if text.startswith(prefix):
                text = text[len(prefix):].strip()
        
        # 移除引号包裹（如果整个答案被引号包裹）
        if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
            text = text[1:-1].strip()
        
        # 智能去除不必要的空格
        text = self._normalize_whitespace(text)
        
        return text

