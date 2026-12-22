import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _list(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


class Settings:
    # ---- which LLM answers questions (set exactly ONE to true) ----
    use_local = _flag("USE_LOCAL")
    use_claude = _flag("USE_CLAUDE")
    use_openai = _flag("USE_OPENAI")
    use_groq = _flag("USE_GROQ")

    # ---- Ollama (also used for embeddings in every mode) ----
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL", os.getenv("LLM_MODEL", "qwen2.5:7b"))
    embedding_model = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
    think = os.getenv("OLLAMA_THINK", "").lower()  # "false" disables thinking on reasoning models

    # ---- Cloud providers ----
    anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    # ---- PostgreSQL (optional: leave DATABASE_URL empty to switch it off) ----
    database_url = os.getenv("DATABASE_URL", "").strip()
    db_allowed_tables = [t.lower() for t in _list("DB_ALLOWED_TABLES", "employees,assets,tickets,software_licenses")]
    db_max_rows = int(os.getenv("DB_MAX_ROWS", "50"))
    db_timeout_ms = int(os.getenv("DB_TIMEOUT_MS", "5000"))
    max_sql_retries = int(os.getenv("MAX_SQL_RETRIES", "1"))

    # ---- Security: login, tokens, limits ----
    jwt_secret = os.getenv("JWT_SECRET", "")
    token_ttl_minutes = int(os.getenv("TOKEN_TTL_MINUTES", "480"))
    admin_username = os.getenv("ADMIN_USERNAME", "admin")
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    rate_limit_per_minute = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
    login_max_failures = int(os.getenv("LOGIN_MAX_FAILURES", "5"))
    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "10"))
    cors_origins = _list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    enable_docs = _flag("ENABLE_DOCS", False)

    # ---- Guardrails ----
    guardrails_on = _flag("GUARDRAILS", True)
    max_question_chars = int(os.getenv("MAX_QUESTION_CHARS", "1000"))
    block_prompt_injection = _flag("BLOCK_PROMPT_INJECTION", True)
    redact_sensitive = _flag("REDACT_SENSITIVE", True)
    groundedness_check = _flag("GROUNDEDNESS_CHECK", False)

    # ---- Usage tracking ----
    usage_db = os.getenv("USAGE_DB") or str(BASE_DIR / "usage.db")
    store_questions = _flag("STORE_QUESTIONS", True)
    cost_per_million_input = float(os.getenv("COST_PER_MILLION_INPUT", "0"))
    cost_per_million_output = float(os.getenv("COST_PER_MILLION_OUTPUT", "0"))

    # ---- App ----
    max_retries = int(os.getenv("MAX_RETRIES", "1"))
    top_k = int(os.getenv("TOP_K", "4"))
    chroma_dir = str(BASE_DIR / os.getenv("CHROMA_DIR", "./chroma_db"))
    upload_dir = BASE_DIR / "uploads"
    collection = "company_it_kb"

    def resolve_provider(self) -> str:
        on = [
            n
            for n, v in (
                ("ollama", self.use_local),
                ("anthropic", self.use_claude),
                ("openai", self.use_openai),
                ("groq", self.use_groq),
            )
            if v
        ]
        if len(on) > 1:
            raise RuntimeError(
                "Set only ONE of USE_LOCAL / USE_CLAUDE / USE_OPENAI / USE_GROQ to true "
                f"(currently on: {', '.join(on)})."
            )
        provider = on[0] if on else "ollama"  # default: local
        keys = {
            "anthropic": ("ANTHROPIC_API_KEY", self.anthropic_api_key),
            "openai": ("OPENAI_API_KEY", self.openai_api_key),
            "groq": ("GROQ_API_KEY", self.groq_api_key),
        }
        if provider in keys and not keys[provider][1]:
            raise RuntimeError(f"{keys[provider][0]} is missing in .env but its provider is enabled.")
        return provider

    def check_security(self) -> None:
        if len(self.jwt_secret) < 32:
            raise RuntimeError(
                "JWT_SECRET is missing or shorter than 32 characters. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )

    @property
    def provider(self) -> str:
        return self.resolve_provider()

    @property
    def model(self) -> str:
        return {
            "ollama": self.ollama_model,
            "anthropic": self.anthropic_model,
            "openai": self.openai_model,
            "groq": self.groq_model,
        }[self.provider]


settings = Settings()
settings.upload_dir.mkdir(exist_ok=True)
settings.resolve_provider()  # fail fast on a bad .env
settings.check_security()
