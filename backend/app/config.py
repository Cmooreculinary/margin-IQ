from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    sqlite_path: str = "margin_iq.db"
    anthropic_api_key: str = ""
    environment: str = "development"
    default_reconciliation_tolerance_pct: float = 2.0
    seed_demo: bool = False
    cors_origins: str = "http://localhost:5173"
    # Demo tenant identity. Overridable so a sandbox can be labelled per
    # prospect without editing the seed module. Leave seed_demo=false for a
    # real engagement -- the demo data is fictional and belongs in demos only.
    demo_tenant_name: str = "Rook & Roast"
    demo_tenant_slug: str = "demo-brand"
    demo_tenant_token: str = "demo-tenant-token"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/drive/callback"

    class Config:
        env_file = ".env"


settings = Settings()
