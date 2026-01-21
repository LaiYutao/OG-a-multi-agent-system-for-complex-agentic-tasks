"""
主入口文件
处理比赛任务的完整流程
"""
import os
import sys
import asyncio
import logging
from typing import List, Dict
from tqdm import tqdm

from oxygent import MAS, Config
from config import CompetitionConfig
from orchestrator_enhanced import EnhancedTaskOrchestrator, create_oxy_space
from processors.task_loader import TaskLoader
from processors.result_writer import ResultWriter

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('task_processing.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


class CompetitionRunner:
    """比赛任务运行器"""
    
    def __init__(self, data_path: str, output_path: str, is_test: bool = False, limit: int = None):
        """
        初始化运行器
        
        Args:
            data_path: 数据文件路径
            output_path: 输出文件路径
            is_test: 是否为测试集
            limit: 限制处理的任务数量（可选）
        """
        self.data_path = data_path
        self.output_path = output_path
        self.is_test = is_test
        self.limit = limit
        self.orchestrator = None
    
    async def run_all_tasks(self):
        """运行所有任务"""
        # 验证配置
        if not CompetitionConfig.validate():
            logger.error("配置验证失败，请检查环境变量")
            return
        
        # 加载任务
        logger.info(f"从 {self.data_path} 加载任务...")
        tasks = TaskLoader.load_tasks(self.data_path)
        
        if not tasks:
            logger.error("未加载到任何任务")
            return
        
        # 应用limit限制
        if self.limit and self.limit > 0:
            tasks = tasks[:self.limit]
            logger.info(f"成功加载 {len(tasks)} 个任务（限制为前 {self.limit} 个）")
        else:
            logger.info(f"成功加载 {len(tasks)} 个任务")
        
        # 创建OxyGent空间并初始化MAS
        logger.info("初始化多智能体系统...")
        oxy_space = create_oxy_space()
        
        results = []
        
        async with MAS(oxy_space=oxy_space) as mas:
            # 创建Orchestrator（使用增强版，包含Planning和Supervision）
            logger.info("初始化任务处理器（增强版：Planning + Supervision）")
            self.orchestrator = EnhancedTaskOrchestrator(mas, is_test=self.is_test)
            
            # 处理每个任务
            logger.info("开始处理任务...")
            
            for task in tqdm(tasks, desc="处理任务"):
                task_id = task.get("task_id", "unknown")
                
                try:
                    # 处理任务
                    answer = await self.orchestrator.process_task(task)
                    
                    # 保存结果
                    result = {
                        "task_id": task_id,
                        "answer": answer
                    }
                    results.append(result)
                    
                    # 实时写入结果（防止中断丢失）
                    ResultWriter.append_result(result, self.output_path)
                    
                    logger.info(f"✓ 任务 {task_id} 完成")
                    
                except Exception as e:
                    logger.error(f"✗ 任务 {task_id} 处理失败: {e}")
                    
                    # 即使失败也要记录
                    result = {
                        "task_id": task_id,
                        "answer": ""
                    }
                    results.append(result)
                    ResultWriter.append_result(result, self.output_path)
        
        # 验证结果
        is_valid, errors = ResultWriter.validate_results(results)
        if not is_valid:
            logger.warning(f"结果验证发现问题: {errors}")
        else:
            logger.info("结果验证通过")
        
        # 转换为JSON数组格式（符合提交要求）
        logger.info("转换为JSON数组格式...")
        ResultWriter.convert_jsonl_to_json_array(self.output_path)
        
        logger.info(f"所有任务处理完成！结果已保存到 {self.output_path}")
        logger.info(f"成功处理: {len([r for r in results if r['answer']])} / {len(results)}")
    
    async def run_single_task(self, task_id: str):
        """
        运行单个任务（用于测试）
        
        Args:
            task_id: 任务ID
        """
        # 加载任务
        task = TaskLoader.load_single_task(self.data_path, task_id)
        
        if not task:
            logger.error(f"未找到任务 {task_id}")
            return
        
        # 创建OxyGent空间并初始化MAS
        oxy_space = create_oxy_space()
        
        async with MAS(oxy_space=oxy_space) as mas:
            # 创建Orchestrator（使用增强版，包含Planning和Supervision）
            logger.info("初始化任务处理器（增强版：Planning + Supervision）")
            self.orchestrator = EnhancedTaskOrchestrator(mas, is_test=self.is_test)
            
            # 处理任务
            logger.info(f"处理任务: {task}")
            answer = await self.orchestrator.process_task(task)
            
            logger.info(f"答案: {answer}")
            
            # 如果有标准答案，显示对比
            if "answer" in task:
                logger.info(f"标准答案: {task['answer']}")
                if answer.strip() == task['answer'].strip():
                    logger.info("✓ 答案正确!")
                else:
                    logger.warning("✗ 答案不匹配")


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="京东多智能体挑战赛任务处理")
    parser.add_argument("--mode", type=str, choices=["valid", "test", "single"], default="valid",
                        help="运行模式: valid(验证集), test(测试集), single(单个任务)")
    parser.add_argument("--task-id", type=str, help="单个任务的ID（仅在single模式下使用）")
    parser.add_argument("--output", type=str, help="输出文件路径（可选）")
    parser.add_argument("--limit", type=int, help="限制处理的任务数量（可选）")
    
    args = parser.parse_args()
    
    # 根据模式选择数据文件
    if args.mode == "valid":
        data_path = CompetitionConfig.VALID_DATA_PATH
        output_path = args.output or "./result_valid.jsonl"
        is_test = False
    elif args.mode == "test":
        data_path = CompetitionConfig.TEST_DATA_PATH
        output_path = args.output or CompetitionConfig.OUTPUT_PATH
        is_test = True
    else:  # single
        data_path = CompetitionConfig.VALID_DATA_PATH  # 默认从验证集加载
        output_path = None
        is_test = False
    
    # 创建运行器
    runner = CompetitionRunner(data_path, output_path, is_test, limit=args.limit)
    
    # 运行
    if args.mode == "single":
        if not args.task_id:
            logger.error("single模式需要提供--task-id参数")
            return
        await runner.run_single_task(args.task_id)
    else:
        await runner.run_all_tasks()


if __name__ == "__main__":
    asyncio.run(main())

