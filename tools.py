import math
import logging
from duckduckgo_search import DDGS

logger = logging.getLogger(__name__)

import re
import os

# Safe Math Evaluator
def calculate(expression: str) -> str:
    """
    Evaluates basic math expressions securely.
    Supports standard arithmetic, trig functions, exponentiation, etc.
    """
    try:
        # Whitelist safe mathematical symbols and functions
        allowed_names = {
            'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
            'sqrt': math.sqrt, 'log': math.log, 'exp': math.exp,
            'pi': math.pi, 'e': math.e, 'pow': math.pow
        }

        # Find all words (sequences of letters) in the expression
        words = re.findall(r'[a-zA-Z]+', expression)
        for word in words:
            if word not in allowed_names:
                return f"Error: Untrusted function or term detected: {word}"

        result = eval(expression, {"__builtins__": None}, allowed_names)
        return str(result)
    except Exception as e:
        logger.error(f"Error evaluating math expression '{expression}': {e}")
        return f"Error calculating: {str(e)}"

# DuckDuckGo Search
def web_search(query: str) -> str:
    """
    Searches the live web using DuckDuckGo and returns structured snippets.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
            if not results:
                return f"No results found for '{query}'"

            output = []
            for i, r in enumerate(results, 1):
                output.append(f"[{i}] {r.get('title')}\nURL: {r.get('href')}\nSummary: {r.get('body')}\n")
            return "\n".join(output)
    except Exception as e:
        logger.error(f"Error performing web search for '{query}': {e}")
        return f"Error performing web search: {str(e)}"

# File parser helper
def read_text_from_file(file_path: str) -> str:
    """
    Helper to read text from files safely.
    """
    try:
        if not os.path.exists(file_path):
            return "Error: File not found."

        # Support basic extensions
        ext = file_path.split('.')[-1].lower()
        if ext in ['txt', 'md', 'py', 'js', 'json', 'csv', 'yaml', 'yml', 'html', 'css']:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        else:
            return f"Unsupported file extension: {ext}. Currently only text-based formats are supported."
    except Exception as e:
        logger.error(f"Error reading file '{file_path}': {e}")
        return f"Error reading file: {str(e)}"

# Registering Tools
TOOLS_METADATA = [
    {
        "name": "web_search",
        "description": "Search the live web for current events, news, tutorials, documentation, and specific information.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query to search the web for."}
            },
            "required": ["query"]
        }
    },
    {
        "name": "calculate",
        "description": "Evaluate complex math calculations, trigonometry, logs, or general arithmetic safely.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "The math expression to calculate (e.g., 'cos(pi/4) * pow(2, 3)')"}
            },
            "required": ["expression"]
        }
    }
]

def execute_tool(name: str, args: dict) -> str:
    """
    Main router to invoke registered tools.
    """
    if name == "web_search":
        return web_search(args.get("query", ""))
    elif name == "calculate":
        return calculate(args.get("expression", ""))
    else:
        return f"Unknown tool: {name}"
