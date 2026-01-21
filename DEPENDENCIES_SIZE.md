# 依赖包磁盘空间估算

## 总体估算

**预计总空间**: 约 **500-800 MB**

（实际空间会根据Python版本、操作系统和已安装的依赖有所不同）

## 详细分类

### 1. 大型依赖包 (300-500 MB)

| 包名 | 估算大小 | 说明 |
|------|---------|------|
| **opencv-python** | 100-150 MB | 视频处理库，包含大量预编译的二进制文件 |
| **pandas** | 50-80 MB | 数据处理库，依赖numpy等 |
| **numpy** (pandas依赖) | 40-60 MB | 数值计算库 |
| **pillow** | 10-20 MB | 图片处理 |
| **scipy** (可能被依赖) | 50-80 MB | 科学计算库 |

### 2. 中型依赖包 (100-200 MB)

| 包名 | 估算大小 | 说明 |
|------|---------|------|
| **lxml** | 20-30 MB | XML/HTML解析 |
| **beautifulsoup4** | 5-10 MB | 网页解析 |
| **httpx** | 10-15 MB | HTTP客户端 |
| **requests** | 5-10 MB | HTTP库 |
| **pdfplumber** | 5-10 MB | PDF处理 |
| **PyPDF2** | 3-5 MB | PDF读取 |
| **python-docx** | 5-10 MB | Word文档 |
| **openpyxl** | 10-15 MB | Excel处理 |
| **python-pptx** | 5-10 MB | PPT处理 |

### 3. 小型依赖包 (50-100 MB)

| 包名 | 估算大小 | 说明 |
|------|---------|------|
| **openai** | 5-10 MB | OpenAI API客户端 |
| **anthropic** | 5-10 MB | Anthropic API客户端 |
| **oxygent** | 5-15 MB | OxyGent框架 |
| **pydantic** | 10-20 MB | 数据验证 |
| **python-dotenv** | 1-2 MB | 环境变量 |
| **jsonlines** | 1-2 MB | JSONL处理 |
| **tqdm** | 3-5 MB | 进度条 |
| **duckduckgo-search** | 5-10 MB | 搜索API |
| 其他小型库 | 10-20 MB | 各种工具库 |

## 按使用场景优化

如果你想减少空间占用，可以考虑以下方案：

### 方案1: 最小化安装（约200-300 MB）

只安装核心依赖，不安装视频处理功能：

```bash
# 从requirements.txt中移除或注释掉：
# opencv-python
# pydub
# SpeechRecognition
```

这样可以节省约150-200 MB空间。

### 方案2: 使用轻量级替代（约400-500 MB）

使用 `opencv-python-headless` 替代 `opencv-python`：

```bash
# 在requirements.txt中替换：
opencv-python-headless>=4.8.0  # 代替 opencv-python
```

这个版本不包含GUI功能，可以节省约50MB。

### 方案3: 按需安装

根据任务类型分批安装：

**基础包**（约100-150 MB）：
```bash
oxygent
openai
requests
beautifulsoup4
python-dotenv
jsonlines
pydantic
```

**文档处理包**（额外100-150 MB）：
```bash
PyPDF2
pdfplumber
python-docx
openpyxl
python-pptx
pandas
```

**多媒体处理包**（额外200-300 MB）：
```bash
pillow
opencv-python
pydub
SpeechRecognition
```

## 实际测试方法

想知道确切的空间占用，可以在安装前后对比：

```bash
# 安装前检查虚拟环境大小
du -sh ~/.conda/envs/oxy_competition  # conda环境
# 或
du -sh .venv  # venv环境

# 安装依赖
pip install -r requirements.txt

# 安装后再次检查
du -sh ~/.conda/envs/oxy_competition
```

## 下载时间估算

根据网络速度：

- **快速网络** (10 Mbps): 约 5-10 分钟
- **中速网络** (5 Mbps): 约 10-20 分钟  
- **慢速网络** (2 Mbps): 约 30-60 分钟

## 建议

1. **如果磁盘空间充足** (> 2GB)：安装完整版，功能最全
2. **如果空间紧张** (500MB - 1GB)：使用方案1或方案2
3. **如果非常紧张** (< 500MB)：按需安装（方案3）

## 额外说明

- 这些估算不包括pip缓存（约额外100-200 MB）
- 可以使用 `pip cache purge` 清理缓存节省空间
- PyPI镜像源（如清华、阿里云）可以加快下载速度

## 总结

**推荐配置**:
- 磁盘可用空间: **至少 1-2 GB**
- 安装时间: **10-20 分钟**（取决于网络）
- 完整功能需要: **约 500-800 MB**

