"""
单任务测试脚本
用于快速测试单个任务的处理流程
"""
import asyncio
import logging
import sys

from oxygent import MAS
from config import CompetitionConfig
from orchestrator_enhanced import EnhancedTaskOrchestrator, create_oxy_space
from processors.task_loader import TaskLoader

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def test_task(task_id: str = None, is_test: bool = False):
    """
    测试单个任务
    
    Args:
        task_id: 任务ID，如果为None则测试第一个任务
        is_test: 是否为测试集
    """
    # 加载任务
    data_path = CompetitionConfig.TEST_DATA_PATH if is_test else CompetitionConfig.VALID_DATA_PATH
    tasks = TaskLoader.load_tasks(data_path)
    
    if not tasks:
        logger.error("未能加载任务")
        return
    
    # 选择任务
    if task_id:
        task = next((t for t in tasks if t.get("task_id") == task_id), None)
        if not task:
            logger.error(f"未找到任务 {task_id}")
            return
    else:
        task = tasks[0]  # 测试第一个任务
    
    logger.info(f"测试任务: {task.get('task_id')}")
    logger.info(f"问题: {task.get('query')}")
    logger.info(f"难度: {task.get('level')}")
    logger.info(f"文件: {task.get('file_name')}")
    if 'answer' in task:
        logger.info(f"标准答案: {task.get('answer')}")
    
    # 创建OxyGent空间
    oxy_space = create_oxy_space()
    
    # 运行任务
    async with MAS(oxy_space=oxy_space) as mas:
        orchestrator = EnhancedTaskOrchestrator(mas, is_test=is_test)
        
        try:
            answer = await orchestrator.process_task(task)
            
            logger.info("="*80)
            logger.info(f"生成答案: {answer}")
            logger.info("="*80)
            
            # 对比标准答案
            if 'answer' in task:
                standard_answer = task.get('answer')
                logger.info(f"标准答案: {standard_answer}")
                
                if answer.strip() == standard_answer.strip():
                    logger.info("✓ 答案完全匹配!")
                else:
                    logger.warning("✗ 答案不匹配")
                    logger.info(f"差异: 生成={repr(answer)}, 标准={repr(standard_answer)}")
        
        except Exception as e:
            logger.error(f"处理失败: {e}", exc_info=True)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="测试单个任务")
    parser.add_argument("task_id", nargs="?", help="任务ID")
    parser.add_argument("--test", action="store_true", help="使用测试集")
    parser.add_argument("--enhanced", action="store_true", help="（已弃用，保留以兼容旧命令）")
    
    args = parser.parse_args()
    
    asyncio.run(test_task(args.task_id, is_test=args.test))

