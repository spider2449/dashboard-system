from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TierIn(BaseModel):
    name: str
    level: int = 0
    can_view: bool = True
    can_view_history: bool = True
    can_manual_check: bool = False
    can_customize: bool = True
    group_ids: list[int] = []


class GroupIn(BaseModel):
    name: str
    description: str = ""


class ServiceIn(BaseModel):
    group_id: int
    name: str
    description: str = ""
    icon: str = "server"
    check_type: str = "http"
    target: str
    expected_status: int = 200
    keyword: str = ""
    interval_sec: int = 60
    timeout_sec: int = 5
    fail_threshold: int = 2
    link_url: str = ""
    enabled: bool = True
    sort_order: int = 0


class UserTierAssign(BaseModel):
    tier_id: int | None = None
    is_admin: bool = False


class AdminUserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    tier_id: int | None = None
    is_admin: bool = False


class LayoutSave(BaseModel):
    visible_service_ids: list[int]
    order: list[int] = []


class NotificationChannelIn(BaseModel):
    type: str  # email/webhook
    name: str
    target: str
    enabled: bool = True
    group_ids: list[int] = []


class SmtpSettingsIn(BaseModel):
    host: str = ""
    port: int = 587
    username: str = ""
    password: str = ""
    from_addr: str = ""
    use_tls: bool = True
    enabled: bool = False
