import os
import json
import httpx
import asyncio
import logging
from typing import AsyncGenerator, List, Dict, Any, Tuple
from tools import execute_tool, TOOLS_METADATA

logger = logging.getLogger(__name__)

# List of supported models across different providers
SUPPORTED_MODELS = [
    # Local NumPy Engine
    {"id": "local/numpy-ai", "name": "NumPy QLoRA + RAG (No API Key Required)", "provider": "local"},
    {"id": "local/priya-ai", "name": "Priya AI (Offline Hinglish Girlfriend & Programmer)", "provider": "local"},
    # OpenAI
    {"id": "openai/gpt-4o-mini", "name": "GPT-4o Mini (OpenAI)", "provider": "openai"},
    {"id": "openai/gpt-4o", "name": "GPT-4o (OpenAI)", "provider": "openai"},
    # Anthropic
    {"id": "anthropic/claude-3-5-sonnet", "name": "Claude 3.5 Sonnet (Anthropic)", "provider": "anthropic"},
    {"id": "anthropic/claude-3-haiku", "name": "Claude 3 Haiku (Anthropic)", "provider": "anthropic"},
    # Gemini
    {"id": "google/gemini-1.5-flash", "name": "Gemini 1.5 Flash (Google)", "provider": "google"},
    {"id": "google/gemini-1.5-pro", "name": "Gemini 1.5 Pro (Google)", "provider": "google"},
    # Ollama (Local)
    {"id": "ollama/llama3", "name": "Llama 3 (Ollama Local)", "provider": "ollama"},
    {"id": "ollama/mistral", "name": "Mistral (Ollama Local)", "provider": "ollama"},
    # OpenRouter
    {"id": "openrouter/auto", "name": "Auto Router (OpenRouter)", "provider": "openrouter"},
    {"id": "openrouter/meta-llama-3-8b-instruct", "name": "Llama 3 8B (OpenRouter)", "provider": "openrouter"},
]

# Helper to load API configurations
def get_api_credentials(provider: str) -> Dict[str, str]:
    if provider == "openai":
        return {
            "key": os.getenv("OPENAI_API_KEY", ""),
            "base_url": os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        }
    elif provider == "anthropic":
        return {
            "key": os.getenv("ANTHROPIC_API_KEY", ""),
            "base_url": os.getenv("ANTHROPIC_API_BASE", "https://api.anthropic.com/v1")
        }
    elif provider == "google":
        return {
            "key": os.getenv("GEMINI_API_KEY", ""),
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai" # Using their OpenAI compatible endpoint if available, or direct
        }
    elif provider == "openrouter":
        return {
            "key": os.getenv("OPENROUTER_API_KEY", ""),
            "base_url": "https://openrouter.ai/api/v1"
        }
    elif provider == "ollama":
        return {
            "key": "ollama",
            "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        }
    return {"key": "", "base_url": ""}

class AIAgent:
    """
    Unified AI Agent Engine supporting Streaming, Tool Calling (ReAct reasoning loop),
    and multi-provider APIs (OpenAI, Anthropic, Gemini, OpenRouter, and local Ollama).
    """

    def __init__(self, model_id: str = "local/numpy-ai", system_prompt: str = None):
        self.model_id = model_id
        self.provider = model_id.split("/")[0] if "/" in model_id else "local"
        self.model_name = model_id.split("/")[1] if "/" in model_id else model_id
        self.system_prompt = system_prompt or "You are a highly intelligent and capable AI assistant with web search and safe math tools."

    async def chat_stream(self, messages: List[Dict[str, Any]]) -> AsyncGenerator[str, None]:
        """
        Main chat streaming handler with full support for recursive Tool-use loop.
        """
        if self.model_id == "local/numpy-ai":
            from local_ai import generate_response_stream
            # Get latest user message
            user_msg = ""
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    user_msg = msg.get("content", "")
                    break
            async for chunk in generate_response_stream(user_msg):
                yield chunk
            return

        if self.model_id == "local/priya-ai":
            from local_ai import generate_priya_response_stream
            # Get latest user message
            user_msg = ""
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    user_msg = msg.get("content", "")
                    break
            async for chunk in generate_priya_response_stream(user_msg):
                yield chunk
            return

        credentials = get_api_credentials(self.provider)

        # Check if credential is missing (except local Ollama)
        if not credentials["key"] and self.provider != "ollama":
            yield f"data: {json.dumps({'error': f'API key for provider `{self.provider}` is missing. Please update your .env file.'})}\n\n"
            return

        # Prepare payload messages
        formatted_messages = []
        if self.system_prompt:
            formatted_messages.append({"role": "system", "content": self.system_prompt})

        for msg in messages:
            # Format according to standard OpenAI payload format
            item = {"role": msg["role"], "content": msg["content"]}
            if msg.get("name"):
                item["name"] = msg["name"]
            if msg.get("tool_call_id"):
                item["tool_call_id"] = msg["tool_call_id"]
            formatted_messages.append(item)

        # Execute reasoning loop
        loop_count = 0
        max_loops = 5

        while loop_count < max_loops:
            loop_count += 1
            headers = {
                "Authorization": f"Bearer {credentials['key']}",
                "Content-Type": "application/json"
            }
            if self.provider == "openrouter":
                headers["HTTP-Referer"] = "https://github.com/ai-agent-platform"
                headers["X-Title"] = "AI Agent Platform"

            payload = {
                "model": self.model_name,
                "messages": formatted_messages,
                "stream": True
            }

            # Only supply tools if supported by the provider
            if self.provider in ["openai", "openrouter", "ollama", "google"]:
                payload["tools"] = [{"type": "function", "function": tool} for tool in TOOLS_METADATA]

            url = f"{credentials['base_url']}/chat/completions"

            # Use custom headers for anthropic if we were doing native Anthropic API,
            # but we use their OpenAI-compatible or fallback formats safely.
            # To keep codebase elegant and ultra-robust, we do standard OpenAI-compatible completions.
            # (Note: Google Gemini and OpenRouter both perfectly implement OpenAI spec. Local Ollama too).

            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    async with client.stream("POST", url, headers=headers, json=payload) as response:
                        if response.status_code != 200:
                            err_body = await response.aread()
                            logger.error(f"API Error {response.status_code}: {err_body}")
                            yield f"data: {json.dumps({'error': f'API error ({response.status_code}): {err_body.decode()}'})}\n\n"
                            return

                        tool_calls_to_assemble = {}
                        async for line in response.iter_lines():
                            if not line.strip():
                                continue
                            if line.startswith("data: "):
                                data_str = line[6:]
                                if data_str.strip() == "[DONE]":
                                    break
                                try:
                                    chunk = json.loads(data_str)
                                    choice = chunk.get("choices", [{}])[0]
                                    delta = choice.get("delta", {})

                                    # Read text streaming content
                                    if delta.get("content"):
                                        content_chunk = delta["content"]
                                        yield f"data: {json.dumps({'content': content_chunk})}\n\n"

                                    # Accumulate Tool Calls
                                    if delta.get("tool_calls"):
                                        for tc in delta["tool_calls"]:
                                            index = tc.get("index", 0)
                                            if index not in tool_calls_to_assemble:
                                                tool_calls_to_assemble[index] = {
                                                    "id": tc.get("id", ""),
                                                    "type": "function",
                                                    "function": {"name": "", "arguments": ""}
                                                }
                                            if tc.get("id"):
                                                tool_calls_to_assemble[index]["id"] = tc["id"]
                                            if tc.get("function", {}).get("name"):
                                                tool_calls_to_assemble[index]["function"]["name"] = tc["function"]["name"]
                                            if tc.get("function", {}).get("arguments"):
                                                tool_calls_to_assemble[index]["function"]["arguments"] += tc["function"]["arguments"]

                                except Exception as e:
                                    logger.warning(f"Error parsing streaming line: {e}")

                        # If no tool calls were generated, reasoning is finished. Break loop.
                        if not tool_calls_to_assemble:
                            break

                        # Process Tool calls sequentially or concurrently
                        # Let user know tools are running
                        for idx, tc in tool_calls_to_assemble.items():
                            tc_id = tc["id"]
                            func_name = tc["function"]["name"]
                            func_args_str = tc["function"]["arguments"]

                            try:
                                func_args = json.loads(func_args_str) if func_args_str else {}
                            except:
                                func_args = {}

                            yield f"data: {json.dumps({'tool_call': {'name': func_name, 'args': func_args, 'id': tc_id}})}\n\n"

                            # Execute tool
                            tool_result = execute_tool(func_name, func_args)

                            # Append assistant action to context
                            formatted_messages.append({
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [{
                                    "id": tc_id,
                                    "type": "function",
                                    "function": {"name": func_name, "arguments": func_args_str}
                                }]
                            })

                            # Append tool result to context
                            formatted_messages.append({
                                "role": "tool",
                                "tool_call_id": tc_id,
                                "name": func_name,
                                "content": tool_result
                            })

                            # Yield tool status completion
                            yield f"data: {json.dumps({'tool_result': {'id': tc_id, 'result': tool_result}})}\n\n"

            except Exception as e:
                logger.error(f"Streaming failed: {e}")
                yield f"data: {json.dumps({'error': f'Request failed: {str(e)}'})}\n\n"
                return
