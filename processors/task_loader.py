"""
任务加载器
负责从JSONL文件读取任务
"""
import json
import jsonlines
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class TaskLoader:
    """任务加载器"""
    
    @staticmethod
    def load_tasks(file_path: str) -> List[Dict]:
        """
        从JSONL文件加载任务
        
        Args:
            file_path: JSONL文件路径
            
        Returns:
            任务列表
        """
        tasks = []
        
        try:
            with jsonlines.open(file_path) as reader:
                for task in reader:
                    tasks.append(task)
            
            logger.info(f"成功加载 {len(tasks)} 个任务")
            return tasks
            
        except FileNotFoundError:
            logger.error(f"任务文件未找到: {file_path}")
            return []
        except Exception as e:
            logger.error(f"加载任务失败: {e}")
            return []
    
    @staticmethod
    def load_single_task(file_path: str, task_id: str) -> Dict:
        """
        加载单个任务
        
        Args:
            file_path: JSONL文件路径
            task_id: 任务ID
            
        Returns:
            任务字典，如果未找到则返回None
        """
        try:
            with jsonlines.open(file_path) as reader:
                for task in reader:
                    if task.get("task_id") == task_id:
                        return task
            
            logger.warning(f"未找到任务: {task_id}")
            return None
            
        except Exception as e:
            logger.error(f"加载任务失败: {e}")
            return None

