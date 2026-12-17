from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración de la app, leída de variables de entorno o del .env."""

    database_url: str = "sqlite:///./liquiverde.db"
    off_base_url: str = "https://world.openfoodfacts.org"
    off_user_agent: str = "LiquiVerde/0.1 (tu-email@ejemplo.com)"
    off_timeout_s: int = 5
    cors_origins: str = "http://localhost:5173"
    knapsack_step_clp: int = 10
    knapsack_explore_factor: float = 1.25

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
