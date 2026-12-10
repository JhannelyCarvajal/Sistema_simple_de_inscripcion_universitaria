import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:1234@localhost:5432/SISTEMA_INSCRIPCION_UNIVERSITARIA",
    )
    secret_key = os.getenv("SECRET_KEY", "cambiar-esta-clave-en-produccion")
    algorithm = os.getenv("ALGORITHM", "HS256")
    access_token_expire_hours = int(os.getenv("ACCESS_TOKEN_EXPIRE_HOURS", "8"))
    max_creditos = int(os.getenv("MAX_CREDITOS", "24"))
    nota_aprobacion = float(os.getenv("NOTA_APROBACION", "51"))
    cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]


settings = Settings()
