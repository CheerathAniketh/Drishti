from config import GENERATION_PROVIDER, GENERATION_MODEL


def get_llm():
    if GENERATION_PROVIDER == "groq":
        from langchain_groq import ChatGroq
        from config import GROQ_API_KEY
        return ChatGroq(model=GENERATION_MODEL, api_key=GROQ_API_KEY,
                        temperature=0.2, max_tokens=1024)
    if GENERATION_PROVIDER == "nvidia":
        from langchain_nvidia_ai_endpoints import ChatNVIDIA
        from config import NVIDIA_API_KEY
        return ChatNVIDIA(model=GENERATION_MODEL, api_key=NVIDIA_API_KEY,
                          temperature=0.2, max_tokens=1024, timeout=90)
    raise ValueError(f"Unknown provider: {GENERATION_PROVIDER}")