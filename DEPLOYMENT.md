# 云服务器部署指南

## 环境要求

- Python 3.10+
- Ubuntu/Debian 系统（推荐）
- 至少 4GB RAM
- 稳定的网络连接（需要访问OpenAI API）

## ⚡ 性能优化策略

系统已内置智能优化策略，自动节省token消耗：

### 快速回答模式（智能判断，零额外开销）
对于以下类型的任务，系统会自动使用**常识快速回答模式**（不执行复杂工具调用）：

#### 1. Level 3 任务
- 通常很复杂，完整执行耗时长且准确率不高
- 自动检测：`level == "3"`

#### 2. 在线视频/影视任务（规划阶段判断）
- **创新点**：在规划阶段就让LLM判断任务可行性，无需额外模块！
- 判断逻辑融入规划提示，**零额外token消耗**
- 能准确识别：
  - ✅ 需要观看电视节目某一集（如"孤独的美食家第X集"）
  - ✅ 需要访问在线视频平台（bilibili、微博视频等）
  - ❌ 不会误判本地文件处理（pptx、pdf、本地mp4等）

**工作原理**：
```python
# 规划提示中包含可行性评估
"如果任务需要访问在线视频网站观看视频，请输出：USE_COMMON_SENSE"

# 检测规划结果
if "USE_COMMON_SENSE" in plan:
    使用常识快速回答
```

**优势**：
- ✅ **零额外开销**：利用规划阶段的LLM调用
- ✅ **智能判断**：LLM理解任务上下文
- ✅ **避免误杀**：准确区分本地/在线资源

**效果统计**：
- Test集：预计40-50个任务使用快速模式（节省约20-25% token）
- 无额外判断开销

**日志标识**：
```
⚡ 检测到Level3任务，使用常识快速回答模式（节省token）
🎬 规划判断：任务需要访问在线视频，切换到常识快速回答模式（节省token）
```

## 快速部署步骤

### 1. 安装系统依赖

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装Python和pip
sudo apt install python3 python3-pip python3-venv -y

# 安装Poppler（pdf2image依赖）
sudo apt install poppler-utils -y

# 安装Playwright依赖
sudo apt install -y \
    libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 \
    libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 \
    libxrandr2 libgbm1 libasound2
```

### 2. 克隆项目

```bash
cd ~
# 上传你的项目文件到服务器，或使用git clone
```

### 3. 创建虚拟环境

```bash
cd ~/oxygent
python3 -m venv venv
source venv/bin/activate
```

### 4. 安装Python依赖

```bash
# 升级pip
pip install --upgrade pip

# 安装依赖
pip install -r requirements.txt

# 安装Playwright浏览器
playwright install chromium
```

### 5. 配置环境变量

```bash
# 创建.env文件
cat > .env << EOF
# OpenAI配置
OPENAI_API_KEY=your_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1

# 备用LLM配置（可选）
FALLBACK_LLM_API_KEY=your_fallback_key
FALLBACK_LLM_BASE_URL=https://api.deepseek.com/v1
FALLBACK_LLM_MODEL=deepseek-chat

# 其他配置
LLM_TIMEOUT=180
FALLBACK_LLM_TIMEOUT=60
EOF

# 修改权限
chmod 600 .env
```

### 6. 验证安装

```bash
# 激活虚拟环境
source venv/bin/activate

# 检查依赖
python -c "
import sys
packages = ['openai', 'pydantic', 'httpx', 'numpy', 'pandas', 'PyPDF2', 'playwright']
for pkg in packages:
    try:
        __import__(pkg)
        print(f'✓ {pkg}')
    except ImportError:
        print(f'✗ {pkg} - NOT INSTALLED')
"
```

### 7. 测试运行

```bash
# 测试单个任务
python test_single_task.py --task_id <task_id>

# 批量处理（限制10个任务）
python main.py --mode valid --limit 10 --output test_result.jsonl
```

## 常见问题

### Q1: Playwright安装失败

```bash
# 如果playwright install失败，尝试：
playwright install-deps
playwright install chromium
```

### Q2: PDF处理失败（poppler未找到）

```bash
# 安装poppler
sudo apt install poppler-utils -y

# 验证安装
pdftoppm -v
```

### Q3: 内存不足

```bash
# 查看内存使用
free -h

# 如果内存不足，可以：
# 1. 减小并发数（main.py中调整）
# 2. 添加swap空间
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Q4: OpenAI API超时

```bash
# 在.env中增加超时时间
LLM_TIMEOUT=300
FALLBACK_LLM_TIMEOUT=120
```

## 生产环境建议

### 1. 使用Screen或Tmux保持会话

```bash
# 安装screen
sudo apt install screen -y

# 创建新会话
screen -S oxygent

# 运行任务
source venv/bin/activate
python main.py --mode test --output submit.jsonl

# 分离会话：Ctrl+A, D
# 重新连接：screen -r oxygent
```

### 2. 使用Systemd服务（可选）

```bash
# 创建服务文件
sudo nano /etc/systemd/system/oxygent.service
```

内容：
```ini
[Unit]
Description=OxyGent Task Processing
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/home/your_username/oxygent
Environment="PATH=/home/your_username/oxygent/venv/bin"
ExecStart=/home/your_username/oxygent/venv/bin/python main.py --mode test --output submit.jsonl
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
sudo systemctl daemon-reload
sudo systemctl start oxygent
sudo systemctl status oxygent
```

### 3. 日志管理

```bash
# 查看实时日志
tail -f oxygent.log

# 限制日志大小（在main.py中配置）
```

### 4. 定时任务

```bash
# 编辑crontab
crontab -e

# 添加定时任务（每天凌晨2点运行）
0 2 * * * cd /home/your_username/oxygent && /home/your_username/oxygent/venv/bin/python main.py --mode test --output submit_$(date +\%Y\%m\%d).jsonl >> /tmp/oxygent_cron.log 2>&1
```

## 性能优化

### 1. 使用国内镜像（可选）

```bash
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 并发控制

在`config.py`中调整：
```python
MAX_CONCURRENT_TASKS = 3  # 根据服务器配置调整
```

### 3. 结果缓存

系统会自动缓存中间结果，如果任务中断，可以继续执行。

## 安全建议

1. **保护API密钥**：
   ```bash
   chmod 600 .env
   # 添加到.gitignore
   echo ".env" >> .gitignore
   ```

2. **防火墙配置**（如果需要Web API）：
   ```bash
   sudo ufw allow 22/tcp  # SSH
   sudo ufw enable
   ```

3. **定期更新依赖**：
   ```bash
   pip list --outdated
   pip install --upgrade <package_name>
   ```

## 故障排查

### 查看系统资源

```bash
# CPU和内存
htop

# 磁盘使用
df -h

# 进程信息
ps aux | grep python
```

### 查看错误日志

```bash
# 查看最近的错误
tail -100 oxygent.log | grep ERROR

# 搜索特定错误
grep "TimeoutError" oxygent.log
```

## 技术支持

如遇到问题：
1. 检查`oxygent.log`日志文件
2. 验证所有依赖都已正确安装
3. 确认API密钥配置正确
4. 检查网络连接是否正常

