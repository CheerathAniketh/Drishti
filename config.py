import os
from dotenv import load_dotenv

load_dotenv()

NVIDIA_API_KEY = os.environ["NVIDIA_API_KEY"]

PARSE_MODEL_URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-parse/parse"
EMBED_MODEL = "nvidia/nemotron-3.5-embed-8b"
RERANK_MODEL = "nvidia/llama-3.2-nv-rerankqa-1b-v2"
GENERATION_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"

CHROMA_DB_PATH = "./drishti_db"