"""
增强版文件工具
扩展OxyGent自带的file_tools，添加目录操作、文件搜索等功能
"""

import os
import sys
import glob
import logging
from pathlib import Path
from typing import List
from pydantic import Field

# 解决模块导入问题
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oxygent.oxy import FunctionHub
from config import CompetitionConfig

logger = logging.getLogger(__name__)

file_tools_enhanced = FunctionHub(name="file_tools_enhanced")


@file_tools_enhanced.tool(
    description="列出指定目录下的所有文件和子目录。可以选择是否递归列出子目录内容"
)
def list_directory(
    directory: str = Field(description="要列出的目录路径"),
    recursive: bool = Field(default=False, description="是否递归列出子目录（True=递归，False=仅当前目录）"),
    pattern: str = Field(default="*", description="文件名模式，如 *.txt, *.log 等，默认为所有文件")
) -> str:
    """
    列出目录内容
    
    Args:
        directory: 目录路径
        recursive: 是否递归
        pattern: 文件名模式
        
    Returns:
        格式化的文件列表字符串
    """
    try:
        # 处理相对路径
        if not os.path.isabs(directory):
            # 检查是否是附件目录
            if directory.startswith(('202', 'test', 'valid')):
                # 尝试从配置的目录查找
                possible_dirs = [
                    os.path.join(CompetitionConfig.TEST_FILES_DIR, directory),
                    os.path.join(CompetitionConfig.VALID_FILES_DIR, directory),
                    os.path.join(CompetitionConfig.get_files_dir('test'), directory),
                    os.path.join(CompetitionConfig.get_files_dir('valid'), directory),
                    directory,
                ]
                
                for possible_dir in possible_dirs:
                    if os.path.exists(possible_dir):
                        directory = possible_dir
                        break
        
        if not os.path.exists(directory):
            return f"错误: 目录 {directory} 不存在"
        
        if not os.path.isdir(directory):
            return f"错误: {directory} 不是一个目录"
        
        results = []
        
        if recursive:
            # 递归搜索
            search_pattern = os.path.join(directory, "**", pattern)
            files = glob.glob(search_pattern, recursive=True)
        else:
            # 仅当前目录
            search_pattern = os.path.join(directory, pattern)
            files = glob.glob(search_pattern)
        
        # 排序并分类
        files = sorted(files)
        dirs = [f for f in files if os.path.isdir(f)]
        regular_files = [f for f in files if os.path.isfile(f)]
        
        # 格式化输出
        results.append(f"目录: {directory}")
        results.append(f"模式: {pattern} ({'递归' if recursive else '非递归'})")
        results.append(f"总计: {len(dirs)} 个目录, {len(regular_files)} 个文件")
        results.append("")
        
        if dirs:
            results.append("【子目录】:")
            for d in dirs:
                rel_path = os.path.relpath(d, directory)
                results.append(f"  📁 {rel_path}")
            results.append("")
        
        if regular_files:
            results.append("【文件】:")
            for f in regular_files:
                rel_path = os.path.relpath(f, directory)
                size = os.path.getsize(f)
                size_str = _format_size(size)
                results.append(f"  📄 {rel_path} ({size_str})")
        
        if not dirs and not regular_files:
            results.append("（空目录或没有匹配的文件）")
        
        return "\n".join(results)
        
    except Exception as e:
        logger.error(f"列出目录失败: {e}")
        return f"错误: 列出目录时发生异常 - {str(e)}"


@file_tools_enhanced.tool(
    description="搜索指定目录下符合条件的文件，支持多种搜索模式（扩展名、文件名关键词等）"
)
def search_files(
    directory: str = Field(description="要搜索的目录路径"),
    pattern: str = Field(description="搜索模式，如 *.log, *report*, test*.txt 等"),
    recursive: bool = Field(default=True, description="是否递归搜索子目录"),
    case_sensitive: bool = Field(default=False, description="是否区分大小写")
) -> str:
    """
    搜索文件
    
    Args:
        directory: 搜索目录
        pattern: 搜索模式
        recursive: 是否递归
        case_sensitive: 是否区分大小写
        
    Returns:
        匹配的文件列表
    """
    try:
        # 处理相对路径（同list_directory）
        if not os.path.isabs(directory):
            if directory.startswith(('202', 'test', 'valid')):
                possible_dirs = [
                    os.path.join(CompetitionConfig.TEST_FILES_DIR, directory),
                    os.path.join(CompetitionConfig.VALID_FILES_DIR, directory),
                    directory,
                ]
                for possible_dir in possible_dirs:
                    if os.path.exists(possible_dir):
                        directory = possible_dir
                        break
        
        if not os.path.exists(directory):
            return f"错误: 目录 {directory} 不存在"
        
        # 构建搜索模式
        if recursive:
            search_pattern = os.path.join(directory, "**", pattern)
        else:
            search_pattern = os.path.join(directory, pattern)
        
        # 执行搜索
        files = glob.glob(search_pattern, recursive=recursive)
        
        # 大小写不敏感处理
        if not case_sensitive:
            # glob默认在Windows上不区分大小写，在Unix上区分
            # 为了跨平台一致，手动实现不区分大小写
            all_files = []
            if recursive:
                for root, dirs, filenames in os.walk(directory):
                    for filename in filenames:
                        all_files.append(os.path.join(root, filename))
            else:
                if os.path.isdir(directory):
                    all_files = [os.path.join(directory, f) for f in os.listdir(directory) 
                                if os.path.isfile(os.path.join(directory, f))]
            
            # 使用通配符匹配（不区分大小写）
            import fnmatch
            pattern_lower = pattern.lower()
            matched_files = []
            for f in all_files:
                filename = os.path.basename(f)
                if fnmatch.fnmatch(filename.lower(), pattern_lower):
                    matched_files.append(f)
            files = sorted(matched_files)
        else:
            files = sorted([f for f in files if os.path.isfile(f)])
        
        # 格式化输出
        results = []
        results.append(f"搜索目录: {directory}")
        results.append(f"搜索模式: {pattern} ({'不区分' if not case_sensitive else '区分'}大小写)")
        results.append(f"递归搜索: {'是' if recursive else '否'}")
        results.append(f"找到 {len(files)} 个文件")
        results.append("")
        
        if files:
            for f in files:
                rel_path = os.path.relpath(f, directory)
                size = os.path.getsize(f)
                size_str = _format_size(size)
                results.append(f"  {rel_path} ({size_str})")
        else:
            results.append("（未找到匹配的文件）")
        
        return "\n".join(results)
        
    except Exception as e:
        logger.error(f"搜索文件失败: {e}")
        return f"错误: 搜索文件时发生异常 - {str(e)}"


@file_tools_enhanced.tool(
    description="统计指定目录下特定类型文件的数量，支持按扩展名过滤"
)
def count_files(
    directory: str = Field(description="要统计的目录路径"),
    extension: str = Field(default="", description="文件扩展名（如 .log, .txt），为空则统计所有文件"),
    recursive: bool = Field(default=False, description="是否递归统计子目录")
) -> str:
    """
    统计文件数量
    
    Args:
        directory: 目录路径
        extension: 文件扩展名
        recursive: 是否递归
        
    Returns:
        统计结果
    """
    try:
        # 处理相对路径
        if not os.path.isabs(directory):
            if directory.startswith(('202', 'test', 'valid')):
                possible_dirs = [
                    os.path.join(CompetitionConfig.TEST_FILES_DIR, directory),
                    os.path.join(CompetitionConfig.VALID_FILES_DIR, directory),
                    directory,
                ]
                for possible_dir in possible_dirs:
                    if os.path.exists(possible_dir):
                        directory = possible_dir
                        break
        
        if not os.path.exists(directory):
            return f"错误: 目录 {directory} 不存在"
        
        # 确保扩展名格式正确
        if extension and not extension.startswith('.'):
            extension = '.' + extension
        
        # 统计文件
        count_total = 0
        count_matched = 0
        file_list = []
        
        if recursive:
            for root, dirs, files in os.walk(directory):
                for filename in files:
                    count_total += 1
                    filepath = os.path.join(root, filename)
                    
                    # 检查扩展名（不区分大小写）
                    if not extension or filename.lower().endswith(extension.lower()):
                        count_matched += 1
                        rel_path = os.path.relpath(filepath, directory)
                        file_list.append(rel_path)
        else:
            if os.path.isdir(directory):
                for filename in os.listdir(directory):
                    filepath = os.path.join(directory, filename)
                    if os.path.isfile(filepath):
                        count_total += 1
                        if not extension or filename.lower().endswith(extension.lower()):
                            count_matched += 1
                            file_list.append(filename)
        
        # 格式化输出
        results = []
        results.append(f"目录: {directory}")
        results.append(f"扩展名过滤: {extension if extension else '（无，统计所有文件）'}")
        results.append(f"递归: {'是' if recursive else '否'}")
        results.append(f"匹配文件数: {count_matched}")
        results.append(f"总文件数: {count_total}")
        results.append("")
        
        if file_list:
            results.append("匹配的文件:")
            for f in sorted(file_list):
                results.append(f"  - {f}")
        
        return "\n".join(results)
        
    except Exception as e:
        logger.error(f"统计文件失败: {e}")
        return f"错误: 统计文件时发生异常 - {str(e)}"


@file_tools_enhanced.tool(
    description="获取文件或目录的详细信息（大小、修改时间、权限等）"
)
def get_file_info(
    path: str = Field(description="文件或目录路径")
) -> str:
    """
    获取文件信息
    
    Args:
        path: 文件或目录路径
        
    Returns:
        文件详细信息
    """
    try:
        if not os.path.exists(path):
            return f"错误: 路径 {path} 不存在"
        
        stat_info = os.stat(path)
        
        results = []
        results.append(f"路径: {path}")
        results.append(f"类型: {'目录' if os.path.isdir(path) else '文件'}")
        results.append(f"大小: {_format_size(stat_info.st_size)}")
        results.append(f"创建时间: {_format_time(stat_info.st_ctime)}")
        results.append(f"修改时间: {_format_time(stat_info.st_mtime)}")
        results.append(f"访问时间: {_format_time(stat_info.st_atime)}")
        
        # 如果是目录，统计内容
        if os.path.isdir(path):
            items = os.listdir(path)
            subdirs = [i for i in items if os.path.isdir(os.path.join(path, i))]
            files = [i for i in items if os.path.isfile(os.path.join(path, i))]
            results.append(f"包含: {len(subdirs)} 个子目录, {len(files)} 个文件")
        
        return "\n".join(results)
        
    except Exception as e:
        logger.error(f"获取文件信息失败: {e}")
        return f"错误: 获取文件信息时发生异常 - {str(e)}"


def _format_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def _format_time(timestamp: float) -> str:
    """格式化时间戳"""
    from datetime import datetime
    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime("%Y-%m-%d %H:%M:%S")

