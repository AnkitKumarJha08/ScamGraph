from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ScamGraph API"

    secret_key: str = "development-only-change-me"

    database_url: str = "sqlite:///./scamgraph.db"

    admin_email: str = "admin@example.com"

    access_token_expire_minutes: int = 60

    frontend_origin: str = "http://localhost:5173"

    # Optional Neo4j Graph Database settings (set in .env when Neo4j is running)
    neo4j_uri: str = ""
    neo4j_user: str = "neo4j"
    neo4j_password: str = "scamgraph123"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()