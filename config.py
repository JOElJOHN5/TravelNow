import os
from dataclasses import dataclass


@dataclass
class AppConfig:
    openrouter_api_key: str
    secondary_openrouter_api_key: str = ""
    flight_api_key: str = ""
    hotel_api_key: str = ""
    model: str = "openai/gpt-oss-120b:free"
    secondary_model: str = "openai/gpt-oss-120b:free"

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls(
            openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
            secondary_openrouter_api_key=os.getenv("SECONDARY_OPENROUTER_API_KEY", ""),
            flight_api_key=os.getenv("FLIGHT_API_KEY", ""),
            hotel_api_key=os.getenv("HOTEL_API_KEY", ""),
            model=os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-120b:free"),
            secondary_model=os.getenv("SECONDARY_OPENROUTER_MODEL", "openai/gpt-oss-120b:free"),
        )