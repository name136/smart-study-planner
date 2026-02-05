# adapt.py
import os
from dotenv import load_dotenv

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")
MODEL_NAME = os.getenv("ADAPT_MODEL", "mistralai/Mistral-7B-Instruct-v0.3")

# Try to import the InferenceClient; if it fails, we'll fall back to transformers
try:
    from huggingface_hub import InferenceClient
    _HAS_HF_CLIENT = True
except Exception:
    _HAS_HF_CLIENT = False

# Lazy import for transformers fallback
_transformer_generator = None
def _init_transformers(model_name="gpt2"):
    global _transformer_generator
    if _transformer_generator is None:
        try:
            from transformers import pipeline
            _transformer_generator = pipeline("text-generation", model=model_name)
        except Exception as e:
            _transformer_generator = None
            raise RuntimeError(f"Failed to initialize local transformers pipeline: {e}")
    return _transformer_generator

# Initialize client if possible
_client = None
if _HAS_HF_CLIENT and HF_TOKEN:
    try:
        _client = InferenceClient(api_key=HF_TOKEN)
    except Exception:
        _client = None

def _extract_text_from_hf_response(resp):
    """
    Normalize possible response shapes from huggingface_hub InferenceClient.text_generation
    into a plain string. Handles dict, list, or plain string.
    """
    if resp is None:
        return ""
    # If the client returned a dict with 'generated_text' or 'text'
    if isinstance(resp, dict):
        # common shapes: {"generated_text": "..."} or {"text": "..."} or {"outputs":[{"generated_text": "..."}]}
        if "generated_text" in resp:
            return resp["generated_text"]
        if "text" in resp:
            return resp["text"]
        if "outputs" in resp and isinstance(resp["outputs"], list) and resp["outputs"]:
            first = resp["outputs"][0]
            if isinstance(first, dict) and "generated_text" in first:
                return first["generated_text"]
    # If it's a list, try to extract from first element
    if isinstance(resp, list) and resp:
        first = resp[0]
        if isinstance(first, dict):
            if "generated_text" in first:
                return first["generated_text"]
            if "text" in first:
                return first["text"]
        if isinstance(first, str):
            return first
    # If it's a plain string
    if isinstance(resp, str):
        return resp
    # Fallback: convert to string
    return str(resp)

def _call_hf_router(prompt, model=MODEL_NAME, max_new_tokens=200, temperature=0.4):
    """
    Call the InferenceClient.text_generation if available.
    Returns normalized text or raises an exception on failure.
    """
    if _client is None:
        raise RuntimeError("Hugging Face InferenceClient not initialized")
    # Some client versions accept prompt as first positional arg, others use 'prompt' kwarg.
    try:
        resp = _client.text_generation(model=model, prompt=prompt, max_new_tokens=max_new_tokens, temperature=temperature, do_sample=True)
    except TypeError:
        # older/newer signature mismatch: try positional prompt first
        resp = _client.text_generation(prompt, model=model, max_new_tokens=max_new_tokens, temperature=temperature, do_sample=True)
    text = _extract_text_from_hf_response(resp)
    return text

def get_adaptive_suggestion(goal, tasks, status: str) -> str:
    completed = [t.title for t in tasks if getattr(t, "status", None) == "completed"]
    pending = [t.title for t in tasks if getattr(t, "status", None) == "pending"]

    prompt = f"""
You are a helpful study coach.

The learner is working on: "{goal.title}"
Status: {status}

Completed tasks: {completed[:10]}
Pending tasks: {pending[:10]}

Give a short, practical suggestion (2–3 sentences) to adjust their plan if needed,
and a brief motivational message (1 sentence). Keep it under 120 words total.

Return plain text only.
"""

    # Try HF router first (server-side). If that fails, fall back to local transformers.
    # Note: keep HF_TOKEN server-side only; do not commit .env with token.
    try:
        if _client is not None:
            text = _call_hf_router(prompt, model=MODEL_NAME, max_new_tokens=200, temperature=0.4)
            if text and len(text.strip()) > 0:
                return text.strip()
            # if empty, fall through to local fallback
    except Exception:
        # swallow and fallback to local pipeline
        pass

    # Local transformers fallback (use a small model like gpt2 if Mistral not available locally)
    try:
        # prefer a compact local model to reduce memory footprint
        local_model = os.getenv("LOCAL_GEN_MODEL", "gpt2")
        gen = _init_transformers(local_model)
        out = gen(prompt, max_new_tokens=200, do_sample=True, temperature=0.7, top_p=0.9, repetition_penalty=1.1)
        # pipeline returns list of dicts with 'generated_text'
        if isinstance(out, list) and out:
            text = out[0].get("generated_text") if isinstance(out[0], dict) else str(out[0])
            return text.strip()
        return str(out).strip()
    except Exception as e:
        # Final fallback: return a short canned suggestion so UI doesn't break
        return "Could not generate a suggestion right now. Keep following your plan and check back later."
