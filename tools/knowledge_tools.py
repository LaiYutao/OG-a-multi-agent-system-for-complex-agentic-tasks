"""
知识库工具
提供对预定义知识库的访问，避免不必要的搜索
"""

import json
import os
from pathlib import Path
from typing import Dict, Optional, List
from pydantic import Field
import logging

# 导入OxyGent的FunctionHub
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from oxygent.oxy import FunctionHub

logger = logging.getLogger(__name__)

# 知识库文件路径
KNOWLEDGE_DIR = Path(__file__).parent.parent / "knowledge"
JD_KNOWLEDGE_FILE = KNOWLEDGE_DIR / "jd_websites.json"

# 创建FunctionHub实例
knowledge_hub = FunctionHub(
    name="knowledge_hub",
    desc="京东相关网站知识库，提供官网、开源项目等信息的快速查询"
)


def load_jd_knowledge() -> Dict:
    """加载京东网站知识库"""
    try:
        with open(JD_KNOWLEDGE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载京东知识库失败: {e}")
        return {}


@knowledge_hub.tool(description="查询京东相关公司的官网信息，直接获取官网URL，无需搜索引擎")
def query_jd_website(
    company_name: str = Field(description="公司名称，如'京东金融'、'京东科技'、'京东物流'、'京东集团'等")
) -> str:
    """
    查询京东相关公司的官网信息
    
    Args:
        company_name: 公司名称，如"京东金融"、"京东科技"、"京东物流"等
        
    Returns:
        包含官网信息的文本描述
        
    Example:
        >>> query_jd_website("京东金融")
        '京东金融官网: https://jr.jd.com
        描述: 京东金融官网，提供金融产品服务'
    """
    logger.info(f"🔍 knowledge_hub.query_jd_website 被调用: company_name={company_name}")
    knowledge = load_jd_knowledge()
    
    if not knowledge:
        return "知识库加载失败，请使用搜索引擎"
    
    companies = knowledge.get("companies", {})
    
    # 查找匹配的公司
    for company_key, company_info in companies.items():
        keywords = company_info.get("keywords", [])
        if company_name in keywords or company_name == company_key:
            # 构建返回信息
            result_lines = [f"✓ 找到 {company_key} 的官网信息："]
            result_lines.append(f"官网: {company_info.get('main_site', '未知')}")
            
            # 添加其他可用链接
            for key, value in company_info.items():
                if key not in ["keywords", "main_site", "description", "products"]:
                    if isinstance(value, str) and value.startswith("http"):
                        result_lines.append(f"{key}: {value}")
            
            # 添加产品列表（如果有）
            if "products" in company_info:
                products = ", ".join(company_info["products"])
                result_lines.append(f"产品服务: {products}")
            
            # 添加描述
            if "description" in company_info:
                result_lines.append(f"描述: {company_info['description']}")
            
            return "\n".join(result_lines)
    
    # 未找到匹配
    available_companies = list(companies.keys())
    return f"未找到 '{company_name}' 的信息。\n可用的京东相关公司: {', '.join(available_companies)}"


def get_jd_product_url_pattern() -> str:
    """
    获取京东商品详情页URL格式
    
    Returns:
        URL格式说明
    """
    knowledge = load_jd_knowledge()
    product_pages = knowledge.get("product_pages", {})
    
    pattern = product_pages.get("pattern", "https://item.jd.com/{商品ID}.html")
    description = product_pages.get("description", "")
    
    return f"京东商品详情页格式: {pattern}\n{description}"


def get_jd_opensource_project(project_name: str) -> str:
    """
    查询京东开源项目信息
    
    Args:
        project_name: 项目名称，如"OxyGent"、"taro-ui"等
        
    Returns:
        项目信息
    """
    knowledge = load_jd_knowledge()
    opensource = knowledge.get("opensource", {})
    projects = opensource.get("projects", {})
    
    if project_name in projects:
        project_info = projects[project_name]
        result_lines = [f"✓ 找到京东开源项目 {project_name}："]
        result_lines.append(f"GitHub: {project_info.get('url', '未知')}")
        if "pypi" in project_info:
            result_lines.append(f"PyPI: {project_info['pypi']}")
        result_lines.append(f"描述: {project_info.get('description', '')}")
        return "\n".join(result_lines)
    
    github_url = opensource.get("github", "https://github.com/jd-opensource")
    available_projects = ", ".join(projects.keys())
    return f"未找到项目 '{project_name}'。\n京东开源主页: {github_url}\n已知项目: {available_projects}"


@knowledge_hub.tool(description="列出所有京东相关公司及其官网。当不确定京东有哪些子公司时使用")
def list_jd_companies() -> str:
    """
    列出所有京东相关公司及其官网
    
    Returns:
        公司列表
    """
    knowledge = load_jd_knowledge()
    companies = knowledge.get("companies", {})
    
    result_lines = ["京东相关公司及官网："]
    for company_name, company_info in companies.items():
        main_site = company_info.get("main_site", "未知")
        description = company_info.get("description", "")
        result_lines.append(f"\n{company_name}: {main_site}")
        if description:
            result_lines.append(f"  {description}")
    
    return "\n".join(result_lines)


def get_disambiguation_rules() -> str:
    """
    获取京东相关公司的区分规则
    
    Returns:
        区分规则说明
    """
    knowledge = load_jd_knowledge()
    disambiguation = knowledge.get("disambiguation_rules", {})
    rules = disambiguation.get("rules", [])
    
    result_lines = ["【重要】京东相关公司区分规则："]
    for rule in rules:
        entities = rule.get("entities", [])
        rule_text = rule.get("rule", "")
        note = rule.get("note", "")
        
        result_lines.append(f"\n涉及: {', '.join(entities)}")
        result_lines.append(f"规则: {rule_text}")
        if note:
            result_lines.append(f"注意: {note}")
    
    return "\n".join(result_lines)


if __name__ == "__main__":
    # 测试
    print("=== 测试1: 查询京东金融 ===")
    print(query_jd_website("京东金融"))
    
    print("\n=== 测试2: 查询京东科技 ===")
    print(query_jd_website("京东科技"))
    
    print("\n=== 测试3: 查询京东物流 ===")
    print(query_jd_website("京东物流"))
    
    print("\n=== 测试4: 列出所有公司 ===")
    print(list_jd_companies())

