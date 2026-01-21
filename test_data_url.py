"""
验证 data:image/png;base64,... 格式是否有效
"""
import base64
from pathlib import Path

# 读取图片
img_path = Path('test_pdf_images/xknca1_page1_dpi200.png')
with open(img_path, 'rb') as f:
    img_bytes = f.read()

screenshot_b64 = base64.b64encode(img_bytes).decode()

# 构造 Data URL
data_url = f"data:image/png;base64,{screenshot_b64}"

print("=== Data URL 验证 ===")
print(f"图片大小: {len(img_bytes)} bytes ({len(img_bytes)/1024:.0f}KB)")
print(f"Base64 长度: {len(screenshot_b64)} 字符")
print(f"Data URL 长度: {len(data_url)} 字符")
print(f"\nData URL 前100字符:")
print(data_url[:100])
print(f"\nData URL 后100字符:")
print(data_url[-100:])

# 验证 Base64 是否有效
print("\n=== Base64 验证 ===")
try:
    # 尝试解码
    decoded = base64.b64decode(screenshot_b64)
    print(f"✓ Base64 解码成功")
    print(f"✓ 解码后大小: {len(decoded)} bytes")
    print(f"✓ 与原图大小一致: {len(decoded) == len(img_bytes)}")
    
    # 检查 PNG 文件头
    png_header = b'\x89PNG\r\n\x1a\n'
    print(f"✓ PNG 文件头正确: {decoded[:8] == png_header}")
except Exception as e:
    print(f"✗ Base64 解码失败: {e}")

# 检查格式是否符合标准
print("\n=== 格式验证 ===")
print(f"✓ 以 'data:image/png;base64,' 开头: {data_url.startswith('data:image/png;base64,')}")
print(f"✓ Base64 部分不含空格: {' ' not in screenshot_b64}")
has_newline = '\n' in screenshot_b64
print(f"✓ Base64 部分不含换行: {not has_newline}")

# 保存一个小的测试 HTML 来验证浏览器是否能显示
print("\n=== 生成测试HTML ===")
html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Data URL 测试</title>
</head>
<body>
    <h1>如果下面能看到图片，说明 Data URL 格式正确</h1>
    <img src="{data_url}" style="max-width: 800px;">
</body>
</html>
"""

with open('test_pdf_images/test_data_url.html', 'w', encoding='utf-8') as f:
    f.write(html_content)

print("✓ 测试HTML已生成: test_pdf_images/test_data_url.html")
print("  用浏览器打开这个文件，如果能看到图片说明 Data URL 格式正确")

