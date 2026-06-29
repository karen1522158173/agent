import os
from typing import List, Dict, Optional

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv():
        return False

load_dotenv()

class HelloAgentsLLM:
    def __init__(
        self,
        model: Optional[str] = None,
        apiKey: Optional[str] = None,
        baseUrl: Optional[str] = None,
        timeout: Optional[int] = None,
    ):
        self.model = model or os.getenv("LLM_MODEL_ID")
        self.apiKey = apiKey or os.getenv("LLM_API_DEEPLEEK_KEY")
        self.baseUrl = baseUrl or os.getenv("LLM_BASE_URL")
        self.timeout = timeout if timeout is not None else int(os.getenv("LLM_TIMEOUT", "60"))

        if not all([self.model, self.apiKey, self.baseUrl]):
            raise ValueError("模型ID、API密钥和服务地址必须被提供或在.env文件中定义。")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError("缺少 openai 依赖，请先运行: pip install openai") from exc

        self.client = OpenAI(
            api_key=self.apiKey,
            base_url=self.baseUrl,
            timeout=self.timeout,
        )

    def think(self, messages: List[Dict[str, str]], temperature: float = 0) -> Optional[str]:
        print(f"你正在调用{self.model}大模型")
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                stream=True,
            )
            print("大模型响应成功")
            collected_content = []
            for chunk in response:
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content or ""
                print(content, end="", flush=True)
                collected_content.append(content)
            print()  # 在流式输出结束后换行
            return "".join(collected_content)

        except Exception as e:
            print(f"❌ 调用LLM API时发生错误: {e}")
            return None

if __name__ == '__main__':
            try:
                llmClient = HelloAgentsLLM()

                exampleMessages = [
                    {"role": "system", "content": "You are a helpful assistant that writes Python code."},
                    {"role": "user", "content": "写一个快速排序算法"}
                ]

                print("--- 调用LLM ---")
                responseText = llmClient.think(exampleMessages)
                if responseText:
                    print("\n\n--- 完整模型响应 ---")
                    print(responseText)

            except ValueError as e:
                print(e)
