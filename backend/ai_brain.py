"""
Unlimited AI Knowledge Brain for AI.ORDER & TARA.

Removes artificial "food only" refusal limits so users can ask ANY question:
  - Chain 1: OpenAI ChatGPT API (when OPENAI_API_KEY is set on backend)
  - Chain 2: Google Gemini API (when valid AIza... GEMINI_API_KEY is set)
  - Chain 3 (100% key-free, always live):
      * Safe AST Math Calculator (+, -, *, /, %, power, sqrt)
      * Live Date / Time / Day
      * Built-in CSE / Coding / AI / General Knowledge answers
      * Live Wikipedia Public REST Summary & Search lookup

Never exposes API keys; never fabricates food prices/discounts.
"""

from __future__ import annotations

import ast
import math
import operator
import os
import re
from datetime import datetime
from typing import Optional
from urllib.parse import quote

import requests

HEADERS = {"User-Agent": "AI.ORDER-Assistant/1.0 (https://ai-food-order.onrender.com)"}

# Safe math operators (zero eval risk)
_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}

# Instant student/CSE/everyday knowledge base (works even offline!)
QUICK_KNOWLEDGE: list[tuple[tuple[str, ...], str]] = [
    (("what is ai", "artificial intelligence", "explain ai"), "Artificial Intelligence (AI) is the field of computer science that builds systems able to perform tasks needing human-like intelligence — such as understanding speech, recognizing images, planning actions, learning from data, and making decisions."),
    (("machine learning", "what is ml"), "Machine Learning (ML) is a branch of AI where computers learn patterns from data instead of being explicitly programmed with every rule. In AI.ORDER, our local TF-IDF + Cosine k-NN model classifies multilingual intents automatically."),
    (("deep learning", "neural network"), "Deep Learning uses multi-layered artificial neural networks to learn complex features from massive datasets — powering voice assistants, image recognition, translation, and large language models."),
    (("what is python", "python language"), "Python is a popular high-level, beginner-friendly programming language widely used for AI/ML, web backends (like FastAPI in AI.ORDER), automation, and data science."),
    (("what is fastapi", "fastapi"), "FastAPI is a fast, modern Python web framework for building REST APIs with automatic data validation (Pydantic) and interactive Swagger docs (/docs)."),
    (("what is flutter", "flutter"), "Flutter is Google's open-source UI toolkit for building natively compiled Android, iOS, web, and desktop apps from a single Dart codebase."),
    (("what is api", "rest api"), "An API (Application Programming Interface) lets two software apps talk to each other. A REST API uses HTTP methods (GET, POST) and JSON data — just like AI.ORDER's frontend and FastAPI backend."),
    (("capital of karnataka",), "The capital of Karnataka is Bengaluru (Bangalore), known as the Silicon Valley of India."),
    (("capital of india",), "The capital of India is New Delhi."),
    (("who built you", "who made you", "who created you", "your creator"), "I am TARA, the AI assistant powering AI.ORDER — built as a smart CSE college project combining FastAPI, Machine Learning, multilingual voice ordering, Swiggy & Zomato price comparison, SquadCart live rooms, and real-time knowledge!"),
    (("what is dbms", "database"), "A DBMS (Database Management System) stores, organizes, and retrieves structured data safely using CRUD operations, queries (SQL), indexing, and transactions."),
    (("what is os", "operating system"), "An Operating System (OS) like Windows, Linux, or Android manages hardware resources (CPU, memory, storage, devices) and provides services for applications."),
    (("tell me a joke", "joke"), "Why do programmers prefer dark mode? Because light attracts bugs! 😄"),
]


def _eval_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 20:
            raise ValueError("Exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1:
        return math.sqrt(_eval_node(node.args[0]))
    raise ValueError("Unsupported expression")


def _try_math(q: str) -> Optional[str]:
    low = q.lower().strip()
    m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", low)
    if m_pct:
        p, v = float(m_pct.group(1)), float(m_pct.group(2))
        ans = round(p * v / 100.0, 4)
        return f"{p:g}% of {v:g} = {ans:g}"

    cleaned = re.sub(r"^(?:what is|calculate|solve|eval|compute)\s+", "", low).strip(" ?=.")
    cleaned = cleaned.replace("×", "*").replace("÷", "/").replace("plus", "+").replace("minus", "-").replace("times", "*")
    if re.fullmatch(r"[\d\s+\-*/().%sqrt]+", cleaned) and any(op in cleaned for op in "+-*/%("):
        try:
            tree = ast.parse(cleaned, mode="eval")
            val = _eval_node(tree.body)
            ans = int(val) if isinstance(val, float) and val.is_integer() else round(val, 4)
            return f"Answer: {ans}"
        except Exception:
            return None
    return None


def _try_clock_date(q: str) -> Optional[str]:
    low = q.lower()
    now = datetime.now()
    if any(w in low for w in ("what time", "current time", "time now", "eshtu gante", "ಸಮಯ")):
        return f"Current server time is {now.strftime('%I:%M %p')} ({now.strftime('%d %b %Y')})."
    if any(w in low for w in ("today's date", "todays date", "date today", "what date", "what day is today", "which day")):
        return f"Today is {now.strftime('%A, %d %B %Y')}."
    return None


def _try_wikipedia(q: str) -> Optional[dict]:
    clean = re.sub(r"^(?:who is|who was|what is|what are|tell me about|explain|define|history of|where is|when was)\s+", "", q.strip(), flags=re.IGNORECASE).strip(" ?.!,'\"")
    if len(clean) < 2:
        return None
    try:
        # Step 1: Direct summary lookup
        r = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(clean.replace(' ', '_'))}",
            headers=HEADERS,
            timeout=3.5,
        )
        if r.status_code == 200:
            data = r.json()
            extract = (data.get("extract") or "").strip()
            if extract and data.get("type") != "disambiguation":
                return {
                    "answer": extract[:520],
                    "source": f"Wikipedia • {data.get('title', clean)}",
                    "url": (data.get("content_urls", {}).get("desktop") or {}).get("page", ""),
                }
        # Step 2: Opensearch fallback for natural phrasing
        sr = requests.get(
            f"https://en.wikipedia.org/w/api.php?action=opensearch&search={quote(clean)}&limit=1&format=json",
            headers=HEADERS,
            timeout=3.5,
        )
        if sr.status_code == 200:
            arr = sr.json()
            if isinstance(arr, list) and len(arr) >= 2 and arr[1]:
                best_title = arr[1][0]
                r2 = requests.get(
                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(best_title.replace(' ', '_'))}",
                    headers=HEADERS,
                    timeout=3.5,
                )
                if r2.status_code == 200:
                    d2 = r2.json()
                    ex2 = (d2.get("extract") or "").strip()
                    if ex2:
                        return {
                            "answer": ex2[:520],
                            "source": f"Wikipedia • {d2.get('title', best_title)}",
                            "url": (d2.get("content_urls", {}).get("desktop") or {}).get("page", ""),
                        }
    except Exception:
        pass
    return None


def _try_llm_apis(question: str, language: str = "english") -> Optional[dict]:
    prompt = f"Answer this question helpfully, concisely, and accurately in {language}. If asked about specific food prices, never invent prices.\n\nQuestion: {question}"
    # 1. OpenAI ChatGPT
    oai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if oai_key:
        try:
            r = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {oai_key}", "Content-Type": "application/json"},
                json={"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "messages": [{"role": "user", "content": prompt}], "max_tokens": 350},
                timeout=8,
            )
            if r.status_code == 200:
                txt = r.json()["choices"][0]["message"]["content"].strip()
                if txt:
                    return {"answer": txt, "engine": "openai", "source": "OpenAI ChatGPT"}
        except Exception:
            pass

    # 2. Google Gemini (only valid AIza... key)
    gem_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gem_key.startswith("AIza"):
        try:
            from google import genai
            client = genai.Client(api_key=gem_key)
            resp = client.models.generate_content(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=prompt)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return {"answer": txt, "engine": "gemini", "source": "Google Gemini"}
        except Exception:
            pass
    return None


def answer_any_question(question: str, language: str = "english") -> dict:
    """Answer literally ANY question (math, time, CSE/AI, GK, Wikipedia, or LLM API)."""
    q = (question or "").strip()
    if not q:
        return {"answer": "Ask me anything — food ordering, math, coding, science, general knowledge, or any AI.ORDER feature!", "engine": "local", "source": "TARA Brain"}

    # 1. Exact instant Math & Clock
    math_ans = _try_math(q)
    if math_ans:
        return {"answer": math_ans, "engine": "math", "source": "AI.ORDER Math Engine"}
    clock_ans = _try_clock_date(q)
    if clock_ans:
        return {"answer": clock_ans, "engine": "clock", "source": "Live Clock"}

    # 2. Full LLM APIs (if valid key is configured in backend env)
    llm = _try_llm_apis(q, language=language)
    if llm:
        return llm

    # 3. Playful / Funny Chat Banter (English, Kanglish, Kannada, Hindi)
    try:
        from smart_chat import get_funny_chat_reply
        funny = get_funny_chat_reply(q, language)
        if funny:
            return {"answer": funny, "engine": "funny_chat", "source": "TARA Comedy Mode"}
    except Exception:
        pass

    # 4. Fast Built-in Knowledge Base
    low = q.lower()
    for keys, ans in QUICK_KNOWLEDGE:
        if any(k in low for k in keys):
            return {"answer": ans, "engine": "knowledge_base", "source": "TARA Knowledge Base"}

    # 4. Live Wikipedia Lookup (key-free real-world GK!)
    wiki = _try_wikipedia(q)
    if wiki:
        return {"answer": wiki["answer"], "engine": "wikipedia", "source": wiki["source"], "url": wiki.get("url", "")}

    # 5. Friendly transparent fallback
    return {
        "answer": f"I searched my knowledge brain for '{q}'. Add a free AIza... GEMINI_API_KEY or OPENAI_API_KEY on Render Environment for unlimited conversational AI replies — or ask me any math, science/GK topic, recipe, or AI.ORDER feature!",
        "engine": "fallback",
        "source": "TARA Brain",
    }
