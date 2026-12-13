"""環境変数 / .env から読む接続設定。"""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "procurement"
    postgres_user: str = "procurement"
    postgres_password: SecretStr

    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr
    neo4j_owl_uri: str = "bolt://127.0.0.1:27687"
    neo4j_yaml_uri: str = "bolt://127.0.0.1:27688"
    neo4j_schema_uri: str = "bolt://127.0.0.1:27689"

    def postgres_url(self, database: str | None = None) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database or self.postgres_db,
        )

    def neo4j_uris(self) -> dict[str, str]:
        return {
            "neo4j-owl": self.neo4j_owl_uri,
            "neo4j-yaml": self.neo4j_yaml_uri,
            "neo4j-schema": self.neo4j_schema_uri,
        }
