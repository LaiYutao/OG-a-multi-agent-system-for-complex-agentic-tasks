"""
测试PDF图片的OCR识别
"""
import base64
from pathlib import Path

# 读取已经保存的测试图片
test_image = Path("test_pdf_images/xknca1_page1_dpi150.png")

if test_image.exists():
    with open(test_image, 'rb') as f:
        img_bytes = f.read()
        screenshot_b64 = base64.b64encode(img_bytes).decode()
    
    print(f"✓ 读取图片: {len(img_bytes)/1024:.0f}KB")
    print(f"✓ Base64: {len(screenshot_b64)} 字符")
    print(f"✓ 前50字符: {screenshot_b64[:50]}...")
    print(f"✓ 后50字符: ...{screenshot_b64[-50:]}")
    
    print("\n现在可以用这个 Base64 字符串测试 LLM")
    print("保存到文件以便使用...")
    
    with open("test_pdf_images/base64_string.txt", 'w') as f:
        f.write(screenshot_b64)
    
    print("✓ Base64 已保存到: test_pdf_images/base64_string.txt")
    print("\n你可以用这个 Base64 在其他工具中测试OCR")
else:
    print(f"✗ 找不到图片: {test_image}")
    print("请先运行生成图片的脚本")

