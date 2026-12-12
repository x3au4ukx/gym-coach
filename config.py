from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    polza_api_key: str = "твой_ключ_из_консоли_polza"
    polza_base_url: str = "https://polza.ai/api/"
    polza_model: str = "deepseek/deepseek-v4-flash"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()