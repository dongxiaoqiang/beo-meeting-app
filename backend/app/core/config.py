from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """运行时配置。

    重构版使用环境变量驱动配置，本机 PG、测试库和后续部署参数都可以不改代码直接切换。
    """

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_prefix="BEO_", extra="ignore")

    app_name: str = "BEO Meeting"
    secret_key: str = "beo-meeting-dev-key"
    access_token_ttl_seconds: int = 86400
    default_admin_password: str = "123456"
    database_url: str = "postgresql+psycopg://postgres:123456@127.0.0.1:5432/beo_meeting"
    upload_folder: Path = PROJECT_ROOT / "data" / "uploads"
    preview_folder: Path = PROJECT_ROOT / "data" / "previews"
    log_folder: Path = PROJECT_ROOT / "data" / "logs"
    app_timezone: str = "Asia/Shanghai"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    zhishu_base_url: str = "http://172.29.128.1:4173"
    zhishu_api_key: str = ""
    copilot_default_model: str = ""
    copilot_function_calling: str = "default"
    copilot_tool_ids: str = "server:beo_meeting"

    public_base_url: str = "http://127.0.0.1:8002"
    kkfileview_base_url: str = "http://127.0.0.1:8012"
    kkfileview_enabled: bool = True
    fileview_token_ttl_seconds: int = 300
    tool_server_token: str = ""

    notification_email_mode: str = "local"
    notification_email_from: str = "beo-meeting@local"
    smtp_host: str = ""
    smtp_port: int = 25
    smtp_username: str = ""
    smtp_password: str = ""

    max_upload_size: int = 100 * 1024 * 1024
    allowed_extensions: set[str] = {
        "ppt", "pptx", "doc", "docx", "pdf", "xls", "xlsx", "png", "jpg", "jpeg",
    }

    @property
    def cors_origin_list(self) -> list[str]:
        """把逗号分隔的 CORS 配置转换成 FastAPI 需要的列表。"""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_folder = resolve_project_path(settings.upload_folder)
    settings.preview_folder = resolve_project_path(settings.preview_folder)
    settings.log_folder = resolve_project_path(settings.log_folder)
    settings.upload_folder.mkdir(parents=True, exist_ok=True)
    settings.preview_folder.mkdir(parents=True, exist_ok=True)
    settings.log_folder.mkdir(parents=True, exist_ok=True)
    return settings


def resolve_project_path(value: Path | str) -> Path:
    """把相对路径解析到项目根目录下。"""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
