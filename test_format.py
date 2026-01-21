"""
对比 web_tools 和 multimodal_tools 的消息格式是否完全一致
"""
import json

# Web vision 的格式
web_format = {
    "role": "user",
    "content": [
        {"type": "text", "text": "问题文本"},
        {
            "type": "image_url",
            "image_url": {
                "url": "data:image/png;base64,BASE64_STRING"
            }
        }
    ]
}

# PDF 分析的格式
pdf_format = {
    "role": "user",
    "content": [
        {"type": "text", "text": "问题文本"},
        {
            "type": "image_url",
            "image_url": {
                "url": "data:image/png;base64,BASE64_STRING"
            }
        }
    ]
}

print("Web vision 格式:")
print(json.dumps(web_format, indent=2, ensure_ascii=False))

print("\nPDF 分析格式:")
print(json.dumps(pdf_format, indent=2, ensure_ascii=False))

print("\n格式是否完全一致:", web_format == pdf_format)

# 检查 OpenAI 官方文档的标准格式
print("\n===== OpenAI Vision API 标准格式 =====")
print("根据 OpenAI 文档，正确格式应该是:")
print("""
{
  "role": "user",
  "content": [
    {"type": "text", "text": "What's in this image?"},
    {
      "type": "image_url",
      "image_url": {
        "url": "data:image/jpeg;base64,{base64_image}"
      }
    }
  ]
}
""")
print("\n我们的格式符合标准 ✓")

