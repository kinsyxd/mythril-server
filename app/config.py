from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///./mythril.db"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.vsellm.ru/v1"
    llm_model: str = "openai/gpt-4o"
    collect_interval: int = 60
    port: int = 8880
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    digest_hour: int = 8

    model_config = {"env_file": ".env"}


settings = Settings()
