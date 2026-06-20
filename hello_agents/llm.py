import os
from typing import Iterator, List, Dict

try:
    from openai import OpenAI
    _has_openai = True
except ImportError:
    OpenAI = None
    _has_openai = False

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> None:
        return None

# Load environment variables from .env file
load_dotenv()

class HelloAgentsLLM:
    """
    HelloAgentsLLM 的 Docstring
    定制LLM客户端
    用于调用任何兼容OpenAI接口的服务，并默认使用流式响应
    """
    
    def __init__(self, model: str = None, api_key: str = None, base_url: str = None, timeout: int = 30):
        """
        初始化HelloAgentsLLM实例
        :param model: 模型ID，默认读取 DEEPSEEK_MODEL_ID（回退 LLM_MODEL_ID）
        :param api_key: API密钥，默认读取 DEEPSEEK_API_KEY（回退 LLM_API_KEY）
        :param base_url: API基础URL，默认读取 DEEPSEEK_BASE_URL（回退 LLM_BASE_URL）
        :param timeout: 超时时间，默认为60秒
        """
        self.model = model or os.getenv("DEEPSEEK_MODEL_ID") or os.getenv("LLM_MODEL_ID")
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY") or os.getenv("LLM_API_KEY")
        self.base_url = base_url or os.getenv("DEEPSEEK_BASE_URL") or os.getenv("LLM_BASE_URL")
        self.timeout = timeout or int(os.getenv("LLM_TIMEOUT", 60))
        
        self.client = None
        if _has_openai and all([self.model, self.api_key, self.base_url]):
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout)



    def think(self, messages: List[Dict[str, str]], stream: bool = True, temperature: float = 0):
        """
        调用LLM进行思考
        :param messages: 消息列表，每条消息包含角色和内容
        :param stream: 是否使用流式响应，默认为True
        :param temperature: 温度参数，控制生成文本的随机性，默认为0
        :return: LLM的响应
        """
        print(f"🧠 正在调用 {self.model} 进行思考...")
        try:
            if self.client is None:
                if not _has_openai:
                    raise ImportError("需要安装 openai SDK: pip install openai")
                raise ValueError("模型ID、API密钥及服务器地址必须提供在项目根目录下的.env中")
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=stream,
                temperature=temperature
            )

            # 处理流式响应
            print("✅ 大语言模型响应成功：")
            collected_content = []
            for chunk in response:
                content = chunk.choices[0].delta.content or ""
                print(content, end="", flush=True)
                collected_content.append(content)
            print()
            return "".join(collected_content)
        except Exception as e:
            print(f"❌ 调用LLM API时发生错误: {e}")
            return None

    def stream_think(self, messages: List[Dict[str, str]], temperature: float = 0) -> Iterator[str]:
        """
        流式调用 LLM，逐 token yield 响应内容（不打印、不收集）。
        供 Agent.run_stream() 使用。
        """
        if self.client is None:
            if not _has_openai:
                raise ImportError("需要安装 openai SDK: pip install openai")
            raise ValueError("模型ID、API密钥及服务器地址必须提供在项目根目录下的.env中")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            stream=True,
            temperature=temperature,
        )
        for chunk in response:
            content = chunk.choices[0].delta.content or ""
            if content:
                yield content
        
if __name__ == "__main__":
    try:
        llm_client = HelloAgentsLLM()

        example_messages = [
            {"role": "system", "content": "You are a helpful assistant who has professional ability to write python code."},
            {"role": "user", "content": "write a quick sort algo code for me."}
        ]

        print("--- invoking LLM ---")
        response_text = llm_client.think(example_messages)

        if response_text:
            print("\n\n --- complete model response ---")
            print(response_text)
    except ValueError as e:
        print(e)
