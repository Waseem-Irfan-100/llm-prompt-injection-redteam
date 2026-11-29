from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore" lets .env hold other variables (DATABASE_URL, JUDGE_MODEL)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    open_api_key: str
    target_model: str = "gpt-5-mini"
    guardrail_version: str = "v0"
    # None = OpenAI. Set to http://localhost:11434/v1 for Ollama.
    llm_base_url: str | None = None


settings = Settings()
