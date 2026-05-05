import os
from typing import Optional

import requests

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

try:
    import openai as legacy_openai
except Exception:
    legacy_openai = None


def _chat_with_openai_client(client, prompt: str, system: Optional[str] = None, model: str = "gpt-4o-mini", max_tokens: int = 200) -> Optional[str]:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.7,
        )
        message = resp.choices[0].message
        return getattr(message, 'content', None) or str(message).strip()
    except Exception:
        return None


def _generate_openai(prompt: str, system: Optional[str] = None, model: str = "gpt-4o-mini", max_tokens: int = 200) -> Optional[str]:
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        return None

    if OpenAI is not None:
        try:
            client = OpenAI(api_key=api_key)
            return _chat_with_openai_client(client, prompt, system=system, model=model, max_tokens=max_tokens)
        except Exception:
            return None

    if legacy_openai is not None:
        try:
            legacy_openai.api_key = api_key
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            resp = legacy_openai.ChatCompletion.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.7,
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            return None

    return None


def _generate_hf_router(prompt: str, model: str = "moonshotai/Kimi-K2-Instruct-0905", max_tokens: int = 200) -> Optional[str]:
    token = os.environ.get('HF_TOKEN') or os.environ.get('HF_API_TOKEN')
    if not token or OpenAI is None:
        return None

    try:
        client = OpenAI(base_url="https://router.huggingface.co/v1", api_key=token)
        return _chat_with_openai_client(client, prompt, model=model, max_tokens=max_tokens)
    except Exception:
        return None


def _generate_hf(prompt: str, model: str = "google/flan-t5-large", max_tokens: int = 200) -> Optional[str]:
    token = os.environ.get('HF_API_TOKEN')
    if not token:
        return None
    url = f"https://api-inference.huggingface.co/models/{model}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"inputs": prompt, "options": {"wait_for_model": True}}
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=30)
        if not r.ok:
            return None
        data = r.json()
        if isinstance(data, dict) and data.get('error'):
            return None
        if isinstance(data, list):
            first = data[0]
            if isinstance(first, dict) and 'generated_text' in first:
                return first['generated_text'].strip()
            if isinstance(first, dict) and 'summary_text' in first:
                return first['summary_text'].strip()
            if isinstance(first, str):
                return first.strip()
        if isinstance(data, dict) and 'generated_text' in data:
            return data['generated_text'].strip()
        if isinstance(data, str):
            return data.strip()
        return None
    except Exception:
        return None


def generate_llm_response(prompt: str, system: Optional[str] = None, model: str = None, max_tokens: int = 200) -> Optional[str]:
    """Try OpenAI first, then Hugging Face Router, then Hugging Face inference."""
    if os.environ.get('OPENAI_API_KEY'):
        out = _generate_openai(prompt, system=system, model=(model or 'gpt-4o-mini'), max_tokens=max_tokens)
        if out:
            return out

    if os.environ.get('HF_TOKEN') or os.environ.get('HF_API_TOKEN'):
        hf_router_model = model or os.environ.get('HF_MODEL') or 'moonshotai/Kimi-K2-Instruct-0905'
        out = _generate_hf_router(prompt, model=hf_router_model, max_tokens=max_tokens)
        if out:
            return out

    hf_model = model or os.environ.get('HF_MODEL') or 'google/flan-t5-large'
    out = _generate_hf(prompt, model=hf_model, max_tokens=max_tokens)
    if out:
        return out

    return None
