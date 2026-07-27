"""Settings, read from the environment or a .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """How the service is configured."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_path: str = "moneditapp.db"
    price_cache_seconds: int = 900

    # Which quoted peso rate to value peso holdings at: oficial, blue, bolsa (MEP),
    # contadoconliqui, cripto or tarjeta.
    dolar_kind: str = "bolsa"

    cors_origins: list[str] = ["http://localhost:5173"]
