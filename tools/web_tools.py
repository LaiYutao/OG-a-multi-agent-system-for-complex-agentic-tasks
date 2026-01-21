"""
网络工具集
包括网页搜索、浏览、信息提取
"""
import json
import re
from typing import Optional, Dict, List
from pydantic import Field
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oxygent.oxy import FunctionHub
import logging

logger = logging.getLogger(__name__)

web_tools = FunctionHub(name="web_tools")


@web_tools.tool(
    description="在网络上搜索信息，返回搜索结果。使用浏览器引擎获取准确结果"
)
def search_web(
    query: str = Field(description="搜索关键词"),
    num_results: int = Field(default=5, description="返回结果数量")
) -> str:
    """网络搜索，使用playwright浏览器引擎（稳定可靠）"""
    try:
        import subprocess
        import sys
        import json
        
        logger.info(f"使用playwright浏览器搜索: {query}")
        
        # 在独立进程中运行playwright（避免asyncio冲突）
        script = f"""
import json
from playwright.sync_api import sync_playwright

query = {repr(query)}
num_results = {num_results}

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        search_url = f"https://www.baidu.com/s?wd={{query}}"
        page.goto(search_url, timeout=30000, wait_until="networkidle")
        
        results = []
        
        # 尝试多种百度搜索结果选择器（百度经常改class名）
        selectors = [
            ".result",           # 旧版
            ".c-container",      # 新版
            "[tpl]",            # 通用属性
            "div[id^='content_left'] > div"  # 直接子元素
        ]
        
        result_items = []
        for selector in selectors:
            result_items = page.query_selector_all(selector)
            if result_items:
                break
        
        # 限制结果数量
        for i, item in enumerate(result_items[:num_results], 1):
            try:
                # 尝试多种标题选择器
                title_elem = (item.query_selector("h3") or 
                             item.query_selector("a") or 
                             item.query_selector(".t"))
                
                # 尝试多种链接选择器
                link_elem = item.query_selector("a")
                
                # 尝试多种摘要选择器
                desc_elem = (item.query_selector(".c-abstract") or 
                            item.query_selector(".c-span9") or
                            item.query_selector("span"))
                
                title = title_elem.inner_text() if title_elem else "N/A"
                link = link_elem.get_attribute("href") if link_elem else "N/A"
                desc = desc_elem.inner_text() if desc_elem else "N/A"
                
                # 过滤无效结果
                if title != "N/A" and link != "N/A":
                    results.append({{
                        "title": title,
                        "link": link,
                        "desc": desc
                    }})
            except Exception as e:
                pass
        
        browser.close()
        print(json.dumps({{"results": results, "total_found": len(result_items)}}, ensure_ascii=False))
except Exception as e:
    print(json.dumps({{"error": str(e)}}))
"""
        
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0 and result.stdout:
            try:
                data = json.loads(result.stdout)
                
                # 检查是否有错误
                if isinstance(data, dict) and "error" in data:
                    logger.error(f"playwright执行错误: {data['error']}")
                    return f"搜索失败: {data['error']}"
                
                # 检查结果
                if isinstance(data, dict) and "results" in data:
                    results_list = data["results"]
                    total_found = data.get("total_found", 0)
                    
                    logger.info(f"playwright找到{total_found}个元素，提取{len(results_list)}条有效结果")
                    
                    if results_list:
                        results = []
                        for i, item in enumerate(results_list, 1):
                            results.append(
                                f"{i}. 标题: {item['title']}\n"
                                f"   链接: {item['link']}\n"
                                f"   摘要: {item['desc']}\n"
                            )
                        return "\n".join(results)
                    else:
                        return f"搜索页面加载成功但未提取到有效结果（找到{total_found}个元素），可能是选择器问题或百度无匹配结果"
                
            except json.JSONDecodeError as e:
                logger.error(f"解析playwright输出失败: {e}, 输出: {result.stdout[:200]}")
                return f"搜索失败: 无法解析搜索结果"
        
        return "搜索未返回结果，请尝试更换关键词"
            
    except ImportError:
        return (
            "错误: playwright未安装\n"
            "请执行以下命令安装:\n"
            "  pip install playwright\n"
            "  playwright install chromium"
        )
    except Exception as e:
        logger.error(f"playwright搜索失败: {e}")
        return f"搜索失败: {str(e)}"


@web_tools.tool(
    description="访问指定URL并提取网页内容。使用浏览器引擎支持JavaScript动态渲染"
)
def browse_web(
    url: str = Field(description="要访问的网页URL"),
    extract_type: str = Field(default="text", description="提取类型: text(纯文本), html(HTML源码)")
) -> str:
    """浏览网页，使用playwright浏览器引擎（稳定可靠）"""
    try:
        import subprocess
        import sys
        import json
        
        logger.info(f"使用playwright浏览器引擎访问: {url}")
        
        # 在独立进程中运行playwright（避免asyncio冲突）
        script = f"""
import json
from playwright.sync_api import sync_playwright

url = {repr(url)}
extract_type = {repr(extract_type)}

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, timeout=30000, wait_until="networkidle")
        
        if extract_type == "html":
            content = page.content()[:50000]
        else:
            content = page.inner_text("body")[:50000]
        
        browser.close()
        print(json.dumps({{"content": content}}, ensure_ascii=False))
except Exception as e:
    print(json.dumps({{"error": str(e)}}))
"""
        
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0 and result.stdout:
            data = json.loads(result.stdout)
            if "content" in data:
                logger.info(f"playwright访问成功，提取{len(data['content'])}字符")
                return data["content"]
            elif "error" in data:
                return f"访问失败: {data['error']}"
        
        return "访问失败: 未能获取网页内容"
                    
    except ImportError:
        return (
            "错误: playwright未安装\n"
            "请执行以下命令安装:\n"
            "  pip install playwright\n"
            "  playwright install chromium"
        )
    except Exception as e:
        logger.error(f"playwright访问失败: {e}")
        return f"访问失败: {str(e)}"
    
    # Playwright失败，降级使用requests
    try:
        import requests
        from bs4 import BeautifulSoup
        
        logger.info(f"playwright失败，降级使用requests访问: {url}")
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        
        if extract_type == "html":
            return response.text[:50000]
        
        # 解析HTML
        soup = BeautifulSoup(response.text, 'lxml')
        
        # 移除script和style标签
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # 提取文本
        text = soup.get_text(separator='\n', strip=True)
        
        # 清理多余空行
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        text = '\n'.join(lines)
        
        if len(text) > 50000:
            text = text[:50000] + "\n...(内容过长，已截断)"
        
        logger.info(f"requests访问成功，提取{len(text)}字符")
        return text if text else "警告: 未能从网页提取到文本内容"
        
    except Exception as e:
        logger.error(f"requests访问也失败: {e}")
        return f"访问失败: {str(e)}"


@web_tools.tool(
    description="使用多模态AI分析网页（适用于包含图片文字、图标等无法直接提取的内容）"
)
def analyze_webpage_with_vision(
    url: str = Field(description="要分析的网页URL"),
    question: str = Field(default="请详细描述这个网页的内容，特别是图片中的文字", description="针对网页的具体问题")
) -> str:
    """截图网页并使用多模态LLM分析（处理图片文字等）"""
    try:
        import subprocess
        import sys
        import json
        import base64
        
        logger.info(f"使用多模态AI分析网页: {url}")
        
        # 步骤1: 使用playwright截图
        screenshot_script = f"""
import json
import base64
from playwright.sync_api import sync_playwright

url = {repr(url)}

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={{"width": 1920, "height": 1080}})
        page.goto(url, timeout=30000, wait_until="networkidle")
        
        # 截图
        screenshot_bytes = page.screenshot(full_page=True)
        screenshot_b64 = base64.b64encode(screenshot_bytes).decode()
        
        browser.close()
        print(json.dumps({{"screenshot": screenshot_b64}}))
except Exception as e:
    print(json.dumps({{"error": str(e)}}))
"""
        
        result = subprocess.run(
            [sys.executable, "-c", screenshot_script],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode != 0 or not result.stdout:
            return f"截图失败: {result.stderr}"
        
        data = json.loads(result.stdout)
        
        if "error" in data:
            return f"截图失败: {data['error']}"
        
        screenshot_b64 = data["screenshot"]
        logger.info(f"截图成功，大小: {len(screenshot_b64)/1024/1024:.2f}MB")
        
        # 步骤2: 使用多模态LLM分析截图
        from openai import OpenAI
        from config import CompetitionConfig
        
        logger.info(f"正在调用多模态LLM分析，请稍候...")
        
        client = OpenAI(
            api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
            base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL,
            timeout=180.0  # 3分钟超时
        )
        
        prompt_text = f"{question}\n\n注意：请特别关注页面中的图片、图标、按钮上的文字，这些可能是关键信息。\n\n【重要】只需要提取内容，不要建议保存文件或其他额外操作。"
        response = client.chat.completions.create(
            model=CompetitionConfig.MULTIMODAL_LLM_MODEL_NAME,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt_text},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{screenshot_b64}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=8000  # 为reasoning model提供足够空间
        )
        
        analysis = response.choices[0].message.content
        logger.info(f"多模态分析成功，长度: {len(analysis)}")
        
        return f"【网页多模态分析结果】\nURL: {url}\n\n{analysis}"
        
    except ImportError as e:
        return f"错误: 缺少依赖 - {e}\n请安装: pip install playwright"
    except Exception as e:
        logger.error(f"多模态分析失败: {e}")
        return f"分析失败: {str(e)}"


@web_tools.tool(
    description="从网页中提取特定信息。可以指定CSS选择器或XPath"
)
def extract_from_webpage(
    url: str = Field(description="网页URL"),
    selector: Optional[str] = Field(default=None, description="CSS选择器"),
    xpath: Optional[str] = Field(default=None, description="XPath表达式"),
    extract_all: bool = Field(default=False, description="是否提取所有匹配项")
) -> str:
    """从网页提取信息"""
    try:
        import requests
        from bs4 import BeautifulSoup
        from lxml import html
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        
        if xpath:
            # 使用XPath
            tree = html.fromstring(response.content)
            elements = tree.xpath(xpath)
            
            if not elements:
                return "未找到匹配的元素"
            
            if extract_all:
                results = []
                for elem in elements:
                    if isinstance(elem, str):
                        results.append(elem)
                    else:
                        results.append(elem.text_content().strip())
                return "\n".join(results)
            else:
                elem = elements[0]
                return elem if isinstance(elem, str) else elem.text_content().strip()
        
        elif selector:
            # 使用CSS选择器
            soup = BeautifulSoup(response.text, 'lxml')
            elements = soup.select(selector)
            
            if not elements:
                return "未找到匹配的元素"
            
            if extract_all:
                return "\n".join([elem.get_text(strip=True) for elem in elements])
            else:
                return elements[0].get_text(strip=True)
        
        else:
            return "错误: 必须提供selector或xpath参数"
            
    except Exception as e:
        logger.error(f"提取网页信息失败: {e}")
        return f"错误: 提取网页信息失败 - {str(e)}"


@web_tools.tool(
    description="获取网页的元数据信息，如标题、描述等"
)
def get_webpage_metadata(
    url: str = Field(description="网页URL")
) -> str:
    """获取网页元数据"""
    try:
        import requests
        from bs4 import BeautifulSoup
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        metadata = {
            "标题": soup.title.string if soup.title else "无标题",
            "URL": url,
        }
        
        # 提取meta标签
        description = soup.find("meta", attrs={"name": "description"})
        if description and description.get("content"):
            metadata["描述"] = description.get("content")
        
        keywords = soup.find("meta", attrs={"name": "keywords"})
        if keywords and keywords.get("content"):
            metadata["关键词"] = keywords.get("content")
        
        # 提取主要标题
        h1_tags = soup.find_all("h1")
        if h1_tags:
            metadata["主要标题"] = [h1.get_text(strip=True) for h1 in h1_tags]
        
        return json.dumps(metadata, ensure_ascii=False, indent=2)
        
    except Exception as e:
        logger.error(f"获取网页元数据失败: {e}")
        return f"错误: 获取网页元数据失败 - {str(e)}"


@web_tools.tool(
    description="智能提取网页中的结构化信息，如产品信息、文章内容等"
)
def extract_structured_info(
    url: str = Field(description="网页URL"),
    info_type: str = Field(default="auto", description="信息类型: product(产品), article(文章), auto(自动检测)")
) -> str:
    """智能提取结构化信息"""
    try:
        import requests
        from bs4 import BeautifulSoup
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        result = {}
        
        # 提取产品信息（适用于电商网站）
        if info_type in ["product", "auto"]:
            # 京东商品页面特殊处理
            if "jd.com" in url:
                result["网站"] = "京东"
                
                # 提取商品名称
                name = soup.find("div", class_="sku-name")
                if name:
                    result["商品名称"] = name.get_text(strip=True)
                
                # 提取价格
                price = soup.find("span", class_="price")
                if price:
                    result["价格"] = price.get_text(strip=True)
                
                # 提取品牌
                brand = soup.find("ul", {"id": "parameter-brand"})
                if brand:
                    result["品牌"] = brand.get_text(strip=True)
        
        # 提取文章信息
        if info_type in ["article", "auto"]:
            # 查找主要内容区域
            article = soup.find("article") or soup.find("main")
            if article:
                result["文章内容"] = article.get_text(separator='\n', strip=True)[:2000]
        
        # 如果没有提取到特定信息，返回通用信息
        if not result:
            result["标题"] = soup.title.string if soup.title else "无标题"
            
            # 提取所有段落
            paragraphs = soup.find_all("p")
            if paragraphs:
                text = "\n".join([p.get_text(strip=True) for p in paragraphs[:10]])
                result["主要内容"] = text
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        logger.error(f"提取结构化信息失败: {e}")
        return f"错误: 提取结构化信息失败 - {str(e)}"

