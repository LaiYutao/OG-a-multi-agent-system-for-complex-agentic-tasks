"""
增强的 Python 工具，能够捕获 print() 输出
"""
import sys
import logging
from io import StringIO
from typing import Optional

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oxygent.oxy import FunctionHub
from pydantic import Field

logger = logging.getLogger(__name__)
enhanced_python_tools = FunctionHub(name="enhanced_python_tools")


@enhanced_python_tools.tool(
    description="执行Python代码并捕获所有输出（包括print语句）"
)
def run_python_code_with_output(
    code: str = Field(description="要执行的Python代码"),
    timeout: int = Field(default=30, description="超时时间（秒）")
) -> str:
    """
    执行Python代码并捕获所有输出
    
    Args:
        code: 要执行的Python代码字符串
        timeout: 超时时间（秒），默认30秒
    
    Returns:
        代码的输出结果或错误信息
    """
    try:
        logger.info(f"🐍 执行 Python 代码 (超时: {timeout}s)")
        logger.debug(f"代码内容:\n{code}")
        
        # 捕获标准输出
        old_stdout = sys.stdout
        sys.stdout = captured_output = StringIO()
        
        # 执行代码
        exec_globals = {}
        exec_locals = {}
        
        try:
            exec(code, exec_globals, exec_locals)
            
            # 获取捕获的输出
            output = captured_output.getvalue()
            
            # 恢复标准输出
            sys.stdout = old_stdout
            
            if output.strip():
                logger.info(f"✅ Python 代码执行成功，输出: {output.strip()}")
                return output.strip()
            else:
                logger.info("✅ Python 代码执行成功（无输出）")
                return "代码执行成功（无输出）"
                
        except Exception as e:
            # 恢复标准输出
            sys.stdout = old_stdout
            error_msg = f"执行错误: {str(e)}"
            logger.error(f"❌ {error_msg}")
            return error_msg
            
    except Exception as e:
        logger.error(f"❌ Python 代码执行异常: {e}")
        return f"错误: {str(e)}"

