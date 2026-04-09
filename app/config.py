from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    groq_api_keys_raw: str | None = Field(default=None, validation_alias="GROQ_API_KEYS")
    groq_api_key: str | None = Field(default=None, validation_alias="GROQ_API_KEY")
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1",
        validation_alias="GROQ_BASE_URL",
    )

    groq_segregator_model: str = Field(
        default="meta-llama/llama-4-scout-17b-16e-instruct",
        validation_alias="GROQ_SEGREGATOR_MODEL",
    )
    groq_extraction_model: str = Field(
        default="meta-llama/llama-4-scout-17b-16e-instruct",
        validation_alias="GROQ_EXTRACTION_MODEL",
    )

    max_llm_retries: int = Field(default=8, validation_alias="MAX_LLM_RETRIES")
    max_page_concurrency: int = Field(default=4, validation_alias="MAX_PAGE_CONCURRENCY")
    page_render_dpi: int = Field(default=144, validation_alias="PAGE_RENDER_DPI")
    chunk_size_id_agent: int = Field(default=2, validation_alias="CHUNK_SIZE_ID_AGENT")
    chunk_size_discharge_agent: int = Field(default=3, validation_alias="CHUNK_SIZE_DISCHARGE_AGENT")
    chunk_size_itemized_agent: int = Field(default=2, validation_alias="CHUNK_SIZE_ITEMIZED_AGENT")

    @property
    def resolved_api_keys(self) -> list[str]:
        if self.groq_api_keys_raw:
            parsed = [
                part.strip()
                for part in self.groq_api_keys_raw.replace("\n", ",").split(",")
                if part.strip()
            ]
            if parsed:
                return parsed
        if self.groq_api_key and self.groq_api_key.strip():
            return [self.groq_api_key.strip()]
        return []


@lru_cache
def get_settings() -> Settings:
    return Settings()
