"""
结果写入器
负责将结果写入JSONL文件
"""
import json
import jsonlines
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class ResultWriter:
    """结果写入器"""
    
    @staticmethod
    def write_results(results: List[Dict], output_path: str) -> bool:
        """
        将结果写入JSONL文件
        
        Args:
            results: 结果列表，每个元素包含task_id和answer
            output_path: 输出文件路径
            
        Returns:
            是否成功
        """
        try:
            with jsonlines.open(output_path, mode='w') as writer:
                for result in results:
                    writer.write(result)
            
            logger.info(f"成功写入 {len(results)} 个结果到 {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"写入结果失败: {e}")
            return False
    
    @staticmethod
    def append_result(result: Dict, output_path: str) -> bool:
        """
        追加单个结果到文件
        
        Args:
            result: 结果字典
            output_path: 输出文件路径
            
        Returns:
            是否成功
        """
        try:
            with jsonlines.open(output_path, mode='a') as writer:
                writer.write(result)
            
            return True
            
        except Exception as e:
            logger.error(f"追加结果失败: {e}")
            return False
    
    @staticmethod
    def write_results_as_json_array(results: List[Dict], output_path: str) -> bool:
        """
        将结果写入JSON数组格式（带缩进）
        
        Args:
            results: 结果列表
            output_path: 输出文件路径
            
        Returns:
            是否成功
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            logger.info(f"成功写入 {len(results)} 个结果到 {output_path} (JSON数组格式)")
            return True
            
        except Exception as e:
            logger.error(f"写入JSON数组失败: {e}")
            return False
    
    @staticmethod
    def convert_jsonl_to_json_array(jsonl_path: str, output_path: str = None) -> bool:
        """
        将JSONL格式转换为JSON数组格式
        
        Args:
            jsonl_path: JSONL文件路径
            output_path: 输出路径（如果为None，则覆盖原文件）
            
        Returns:
            是否成功
        """
        try:
            results = []
            with jsonlines.open(jsonl_path, mode='r') as reader:
                for obj in reader:
                    results.append(obj)
            
            # 去重（保留最后一次结果）
            unique_results = {}
            for result in results:
                task_id = result.get("task_id")
                if task_id:
                    unique_results[task_id] = result
            
            results = list(unique_results.values())
            
            output_path = output_path or jsonl_path
            return ResultWriter.write_results_as_json_array(results, output_path)
            
        except Exception as e:
            logger.error(f"转换格式失败: {e}")
            return False
    
    @staticmethod
    def validate_results(results: List[Dict]) -> tuple[bool, List[str]]:
        """
        验证结果格式
        
        Args:
            results: 结果列表
            
        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []
        
        # 检查必需字段
        for i, result in enumerate(results):
            if "task_id" not in result:
                errors.append(f"结果 {i} 缺少 task_id 字段")
            
            if "answer" not in result:
                errors.append(f"结果 {i} 缺少 answer 字段")
        
        # 检查重复的task_id
        task_ids = [r.get("task_id") for r in results if "task_id" in r]
        duplicate_ids = [tid for tid in task_ids if task_ids.count(tid) > 1]
        if duplicate_ids:
            errors.append(f"发现重复的 task_id: {set(duplicate_ids)}")
        
        return len(errors) == 0, errors

