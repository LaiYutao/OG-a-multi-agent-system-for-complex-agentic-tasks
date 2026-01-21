"""
直接测试LLM能否识别图片（不涉及PDF转换）
使用已经保存好的图片文件
"""
import base64
import sys
sys.path.insert(0, '/mnt/d/ABdocument/oxygent')

from openai import OpenAI
from config import CompetitionConfig

# 读取已保存的图片
print("1. 读取图片...")
with open('test_pdf_images/xknca1_page1_dpi200.png', 'rb') as f:
    img_bytes = f.read()

screenshot_b64 = base64.b64encode(img_bytes).decode()
print(f"   ✓ 图片大小: {len(img_bytes)/1024:.0f}KB")
print(f"   ✓ Base64: {len(screenshot_b64)} 字符")

# 按照 analyze_webpage_with_vision 完全一样的方式调用
print("\n2. 初始化OpenAI客户端...")
client = OpenAI(
    api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
    base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL,
    timeout=180.0
)
print(f"   ✓ Model: {CompetitionConfig.MULTIMODAL_LLM_MODEL_NAME}")
print(f"   ✓ Base URL: {CompetitionConfig.MULTIMODAL_LLM_BASE_URL[:50] if CompetitionConfig.MULTIMODAL_LLM_BASE_URL else 'None'}...")

print("\n3. 调用LLM分析...")
response = client.chat.completions.create(
    model=CompetitionConfig.MULTIMODAL_LLM_MODEL_NAME,
    messages=[
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "请识别这张图片中的所有文字内容。\n\n注意：请逐字逐句地输出所有识别到的文字，包括标题、表格、列表、正文。"},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{screenshot_b64}"
                    }
                }
            ]
        }
    ],
    max_tokens=2000
)

result = response.choices[0].message.content
print(f"   ✓ LLM返回长度: {len(result) if result else 0} 字符")

if result:
    print(f"\n4. 识别结果（前500字符）:")
    print(result[:500])
    
    # 查找"人寿"
    if "人寿" in result:
        import re
        matches = re.findall(r'[\u4e00-\u9fa5]*人寿[\u4e00-\u9fa5]*', result)
        print(f"\n5. 找到'人寿'相关: {set(matches)}")
    else:
        print("\n5. 未找到'人寿'")
else:
    print("\n❌ LLM返回空内容！")

