"""
测试 knowledge_hub 工具是否能被 OxyGent 正确调用
"""
import sys
import asyncio
sys.path.insert(0, 'OxyGent')

from oxygent import MAS, oxy
from tools.knowledge_tools import knowledge_hub
from config import CompetitionConfig


async def test_knowledge_hub():
    """测试知识库工具"""
    
    # 创建简单的 OxyGent 空间
    oxy_space = [
        oxy.HttpLLM(
            name="default_llm",
            api_key=CompetitionConfig.DEFAULT_LLM_API_KEY,
            base_url=CompetitionConfig.DEFAULT_LLM_BASE_URL,
            model_name=CompetitionConfig.DEFAULT_LLM_MODEL_NAME,
        ),
        knowledge_hub,
        oxy.ReActAgent(
            name="test_agent",
            tools=["knowledge_hub"],
            llm_model="default_llm",
        ),
    ]
    
    # 测试调用
    print("=" * 60)
    print("测试 query_jd_website 工具调用")
    print("=" * 60)
    
    async with MAS(oxy_space=oxy_space) as mas:
        payload = {
            "query": "请使用 query_jd_website 工具查询京东零售的官网信息",
            "target_agent_name": "test_agent",
        }
        
        response = await mas.chat_with_agent(payload=payload)
        
        print("\n响应:")
        print(response.answer if hasattr(response, 'answer') else response)
        print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(test_knowledge_hub())

