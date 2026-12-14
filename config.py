import os
from dotenv import load_dotenv

load_dotenv()

NVIDIA_API_KEY = os.environ["NVIDIA_API_KEY"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]
PARSE_MODEL_URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-parse/parse"
EMBED_MODEL = "nvidia/nemotron-3.5-embed-8b"
RERANK_MODEL = "nvidia/nemotron-3.5-rerank-8b"
GENERATION_MODEL = "openai/gpt-oss-120b"
GENERATION_PROVIDER = "groq"
CHROMA_DB_PATH = "./drishti_db"