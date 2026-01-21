"""
多模态工具集
包括PDF、图片、音频、视频、Office文档处理
"""
import os
import base64
import json
from typing import Optional, List
from pydantic import Field
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oxygent.oxy import FunctionHub
import logging

logger = logging.getLogger(__name__)

multimodal_tools = FunctionHub(name="multimodal_tools")


@multimodal_tools.tool(
    description="读取PDF文件内容，提取其中的文本信息。如果是扫描件PDF，会自动使用OCR/多模态识别"
)
def read_pdf(
    file_path: str = Field(description="PDF文件路径")
) -> str:
    """读取PDF文件内容，支持文本PDF和扫描件PDF"""
    try:
        import PyPDF2
        import pdfplumber
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        # 先尝试使用pdfplumber（更准确）
        try:
            with pdfplumber.open(file_path) as pdf:
                text = ""
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text += f"\n=== 第{i+1}页 ===\n{page_text}"
                if text.strip():
                    logger.info(f"成功提取PDF文本，共{len(text)}字符")
                    return text
        except Exception as e:
            logger.warning(f"pdfplumber提取失败，尝试PyPDF2: {e}")
        
        # 如果pdfplumber失败，使用PyPDF2
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            for i, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text += f"\n=== 第{i+1}页 ===\n{page_text}"
        
        if not text.strip():
            # 文本提取失败，尝试使用多模态LLM分析（可能是扫描件）
            logger.warning(f"PDF文本提取为空，尝试使用多模态LLM分析")
            
            # 直接内联多模态分析代码，不调用其他工具
            try:
                from openai import OpenAI
                from config import CompetitionConfig
                import pdf2image
                
                logger.info(f"使用多模态LLM分析PDF: {file_path}")
                
                # 将PDF转换为图片（DPI 200保证清晰度）
                images = pdf2image.convert_from_path(file_path, dpi=300)
                logger.info(f"PDF转换为{len(images)}张图片")
                
                # 调用多模态LLM分析每一页（完全参考 analyze_webpage_with_vision 的实现）
                client = OpenAI(
                    api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
                    base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL,
                    timeout=180.0
                )
                
                all_text = ""
                for i, image in enumerate(images[:10]):  # 限制前10页
                    # 转为base64（确保RGB模式）
                    import io
                    original_mode = image.mode
                    if image.mode != 'RGB':
                        logger.info(f"第{i+1}页图片模式: {image.mode} -> RGB")
                        image = image.convert('RGB')
                    buffered = io.BytesIO()
                    image.save(buffered, format="PNG")
                    img_bytes = buffered.getvalue()
                    screenshot_b64 = base64.b64encode(img_bytes).decode()
                    
                    img_size_kb = len(img_bytes) / 1024
                    logger.info(f"第{i+1}页图片: {img_size_kb:.1f}KB, 分辨率: {image.size}, 模式: {original_mode}")
                    logger.info(f"正在调用多模态LLM分析第{i+1}页，请稍候...")
                    
                    # 完全按照 analyze_webpage_with_vision 的方式调用
                    prompt_text = "请识别图片中的所有文字。\n\n注意：请特别关注图片中的文字、表格内容，这些可能是关键信息。\n\n【重要】只需要提取内容，不要建议保存文件或其他额外操作。"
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
                    
                    page_text = response.choices[0].message.content
                    logger.info(f"多模态分析成功，长度: {len(page_text) if page_text else 0}")
                    
                    if not page_text or not page_text.strip():
                        logger.warning(f"⚠️ 第{i+1}页LLM返回空内容！")
                        page_text = "[识别失败：LLM返回空内容]"
                    
                    all_text += f"\n\n=== 第{i+1}页（多模态识别）===\n{page_text}"
                
                return all_text if all_text.strip() else "PDF为空或无法识别"
                
            except Exception as e:
                logger.error(f"多模态PDF分析失败: {e}")
                return f"错误: PDF无法读取（文本提取和多模态分析均失败） - {str(e)}"
        
        return text
        
    except Exception as e:
        logger.error(f"读取PDF失败: {e}")
        return f"错误: 读取PDF失败 - {str(e)}"


@multimodal_tools.tool(
    description="使用多模态大模型分析PDF内容（适用于扫描件PDF或图片PDF）"
)
def analyze_pdf_with_vision(
    file_path: str = Field(description="PDF文件路径"),
    question: Optional[str] = Field(default="请详细提取这个PDF中的所有文本内容", description="针对PDF的具体问题")
) -> str:
    """使用多模态LLM分析PDF（处理扫描件）"""
    try:
        from openai import OpenAI
        from config import CompetitionConfig
        import pdf2image
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        logger.info(f"使用多模态LLM分析PDF: {file_path}")
        
        # 将PDF转换为图片（DPI 300保证清晰度）
        try:
            images = pdf2image.convert_from_path(file_path, dpi=300)
            logger.info(f"PDF转换为{len(images)}张图片")
        except Exception as e:
            return f"错误: PDF转图片失败 - {str(e)}\n提示: 可能需要安装 poppler (sudo apt install poppler-utils)"
        
        # 调用多模态LLM分析每一页（完全参考 analyze_webpage_with_vision 的实现）
        logger.info(f"正在调用多模态LLM分析，请稍候...")
        
        client = OpenAI(
            api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
            base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL,
            timeout=180.0
        )
        
        all_text = ""
        for i, image in enumerate(images[:10]):  # 限制前10页，避免token过多
            # 转为base64（确保RGB模式）
            import io
            original_mode = image.mode
            if image.mode != 'RGB':
                logger.info(f"第{i+1}页图片模式: {image.mode} -> RGB")
                image = image.convert('RGB')
            buffered = io.BytesIO()
            image.save(buffered, format="PNG")
            img_bytes = buffered.getvalue()
            screenshot_b64 = base64.b64encode(img_bytes).decode()
            
            img_size_kb = len(img_bytes) / 1024
            logger.info(f"第{i+1}页图片: {img_size_kb:.1f}KB, 分辨率: {image.size}, 模式: {original_mode}")
            
            # 完全按照 analyze_webpage_with_vision 的方式调用
            prompt_text = f"{question}\n\n注意：请特别关注图片中的文字、表格内容，这些可能是关键信息。\n\n【重要】只需要提取内容，不要建议保存文件或其他额外操作。"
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
            
            page_text = response.choices[0].message.content
            logger.info(f"多模态分析成功，长度: {len(page_text) if page_text else 0}")
            
            if not page_text or not page_text.strip():
                logger.warning(f"⚠️ 第{i+1}页LLM返回空内容！")
                page_text = "[识别失败：LLM返回空内容]"
            
            all_text += f"\n\n=== 第{i+1}页（多模态识别）===\n{page_text}"
        
        return all_text
        
    except Exception as e:
        logger.error(f"多模态PDF分析失败: {e}")
        return f"错误: 多模态PDF分析失败 - {str(e)}"


@multimodal_tools.tool(
    description="分析图片内容，使用多模态大模型理解图片中的信息。可以识别文字、物体、场景等"
)
def analyze_image(
    file_path: str = Field(description="图片文件路径"),
    question: Optional[str] = Field(default="请详细描述这张图片的内容", description="针对图片的具体问题")
) -> str:
    """分析图片内容"""
    try:
        from openai import OpenAI
        from config import CompetitionConfig
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        # 读取图片并转为base64
        with open(file_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode('utf-8')
        
        # 获取文件扩展名
        ext = os.path.splitext(file_path)[1].lower()
        mime_type_map = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.webp': 'image/webp'
        }
        mime_type = mime_type_map.get(ext, 'image/jpeg')
        
        # 调用多模态LLM
        client = OpenAI(
            api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
            base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL
        )
        
        response = client.chat.completions.create(
            model=CompetitionConfig.MULTIMODAL_LLM_MODEL_NAME,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": question},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=2000
        )
        
        return response.choices[0].message.content
        
    except Exception as e:
        logger.error(f"分析图片失败: {e}")
        return f"错误: 分析图片失败 - {str(e)}"


@multimodal_tools.tool(
    description="转录音频文件为文字。支持mp3、wav、m4a等格式"
)
def transcribe_audio(
    file_path: str = Field(description="音频文件路径"),
    language: str = Field(default="zh", description="语言代码，如zh(中文)、en(英文)")
) -> str:
    """转录音频为文字"""
    try:
        from openai import OpenAI
        from config import CompetitionConfig
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        # 使用OpenAI Whisper API
        client = OpenAI(
            api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
            base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL
        )
        
        with open(file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language=language
            )
        
        return transcript.text
        
    except Exception as e:
        logger.error(f"转录音频失败: {e}")
        # 尝试使用本地speech_recognition作为备选
        try:
            import speech_recognition as sr
            recognizer = sr.Recognizer()
            
            # 如果是mp3，先转换为wav
            audio_path = file_path
            if file_path.lower().endswith('.mp3'):
                from pydub import AudioSegment
                audio = AudioSegment.from_mp3(file_path)
                audio_path = file_path.replace('.mp3', '_temp.wav')
                audio.export(audio_path, format="wav")
            
            with sr.AudioFile(audio_path) as source:
                audio_data = recognizer.record(source)
                text = recognizer.recognize_google(audio_data, language=language)
            
            # 清理临时文件
            if audio_path != file_path and os.path.exists(audio_path):
                os.remove(audio_path)
            
            return text
        except Exception as e2:
            logger.error(f"本地转录也失败: {e2}")
            return f"错误: 转录音频失败 - {str(e)}"


@multimodal_tools.tool(
    description="分析视频内容。可以提取视频中的关键帧并分析"
)
def analyze_video(
    file_path: str = Field(description="视频文件路径"),
    question: str = Field(default="请描述视频内容", description="针对视频的具体问题"),
    sample_rate: int = Field(default=30, description="采样率，每多少帧提取一次")
) -> str:
    """分析视频内容"""
    try:
        import cv2
        from openai import OpenAI
        from config import CompetitionConfig
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        # 打开视频
        video = cv2.VideoCapture(file_path)
        if not video.isOpened():
            return f"错误: 无法打开视频文件 {file_path}"
        
        # 获取视频信息
        fps = video.get(cv2.CAP_PROP_FPS)
        total_frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        # 提取关键帧（最多提取10帧）
        frames_to_extract = min(10, max(1, total_frames // sample_rate))
        frame_indices = [int(i * total_frames / frames_to_extract) for i in range(frames_to_extract)]
        
        base64_frames = []
        for idx in frame_indices:
            video.set(cv2.CAP_PROP_POS_FRAMES, idx)
            success, frame = video.read()
            if success:
                # 转换为JPEG并编码为base64
                _, buffer = cv2.imencode('.jpg', frame)
                base64_frame = base64.b64encode(buffer).decode('utf-8')
                base64_frames.append(base64_frame)
        
        video.release()
        
        if not base64_frames:
            return "错误: 未能从视频中提取帧"
        
        # 使用多模态LLM分析
        client = OpenAI(
            api_key=CompetitionConfig.MULTIMODAL_LLM_API_KEY,
            base_url=CompetitionConfig.MULTIMODAL_LLM_BASE_URL
        )
        
        # 构建消息内容
        content = [
            {"type": "text", "text": f"{question}\n\n视频时长: {duration:.2f}秒，总帧数: {total_frames}，FPS: {fps:.2f}"}
        ]
        
        # 添加所有帧
        for i, base64_frame in enumerate(base64_frames):
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_frame}"
                }
            })
        
        response = client.chat.completions.create(
            model=CompetitionConfig.MULTIMODAL_LLM_MODEL_NAME,
            messages=[{"role": "user", "content": content}],
            max_tokens=3000
        )
        
        return response.choices[0].message.content
        
    except Exception as e:
        logger.error(f"分析视频失败: {e}")
        return f"错误: 分析视频失败 - {str(e)}"


@multimodal_tools.tool(
    description="读取Word文档(.docx)内容"
)
def read_docx(
    file_path: str = Field(description="Word文档路径")
) -> str:
    """读取Word文档"""
    try:
        from docx import Document
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        doc = Document(file_path)
        text = ""
        
        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                text += para.text + "\n"
        
        # 也提取表格内容
        for table in doc.tables:
            text += "\n[表格]\n"
            for row in table.rows:
                row_text = " | ".join([cell.text for cell in row.cells])
                text += row_text + "\n"
        
        return text if text.strip() else "警告: 文档中未找到文本内容"
        
    except Exception as e:
        logger.error(f"读取Word文档失败: {e}")
        return f"错误: 读取Word文档失败 - {str(e)}"


@multimodal_tools.tool(
    description="读取Excel文件内容"
)
def read_excel(
    file_path: str = Field(description="Excel文件路径"),
    sheet_name: Optional[str] = Field(default=None, description="工作表名称，默认读取第一个")
) -> str:
    """读取Excel文件"""
    try:
        import pandas as pd
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        # 读取Excel
        if sheet_name:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            result = f"工作表: {sheet_name}\n"
            result += df.to_string(index=False)
        else:
            # 读取所有工作表
            excel_file = pd.ExcelFile(file_path)
            result = f"Excel文件包含 {len(excel_file.sheet_names)} 个工作表: {', '.join(excel_file.sheet_names)}\n\n"
            
            for sheet in excel_file.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet)
                result += f"\n=== 工作表: {sheet} ===\n"
                result += df.to_string(index=False) + "\n"
        
        return result
        
    except Exception as e:
        logger.error(f"读取Excel失败: {e}")
        return f"错误: 读取Excel失败 - {str(e)}"


@multimodal_tools.tool(
    description="读取PowerPoint文件(.pptx)内容"
)
def read_pptx(
    file_path: str = Field(description="PowerPoint文件路径")
) -> str:
    """读取PowerPoint文件"""
    try:
        from pptx import Presentation
        
        if not os.path.exists(file_path):
            return f"错误: 文件 {file_path} 不存在"
        
        prs = Presentation(file_path)
        text = f"PowerPoint文件包含 {len(prs.slides)} 页\n\n"
        
        for i, slide in enumerate(prs.slides, 1):
            text += f"\n=== 第{i}页 ===\n"
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    text += shape.text + "\n"
                
                # 提取表格
                if shape.has_table:
                    text += "[表格]\n"
                    for row in shape.table.rows:
                        row_text = " | ".join([cell.text for cell in row.cells])
                        text += row_text + "\n"
        
        return text if len(text) > 50 else "警告: PowerPoint中未找到文本内容"
        
    except Exception as e:
        logger.error(f"读取PowerPoint失败: {e}")
        return f"错误: 读取PowerPoint失败 - {str(e)}"

