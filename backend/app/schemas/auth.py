from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.models.enums import UserRole
from app.schemas.fields import NameStr, NormalizedEmailStr, PhoneStr


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: NormalizedEmailStr
    first_name: str
    last_name: str
    phone: str | None = None
    whatsapp: str | None = None
    role: UserRole
    declaration_titular: bool
    has_title_or_authorization: bool = False
    is_active: bool
    is_staff: bool = False
    created_at: datetime

    @computed_field
    @property
    def can_publish_for_others(self) -> bool:
        """True solo para la cuenta institucional que publica por terceros."""
        from app.core.config import get_settings

        return self.email.strip().lower() == get_settings().institutional_email_normalized


class UserRegister(BaseModel):
    email: NormalizedEmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: NameStr
    last_name: NameStr
    phone: PhoneStr = None
    whatsapp: PhoneStr = None
    role: UserRole = UserRole.SEEKER
    declaration_titular: bool | None = None
    has_title_or_authorization: bool | None = None

    @field_validator("phone")
    @classmethod
    def _phone_required_for_owner(cls, value: str | None, info) -> str | None:
        # La obligatoriedad por rol se valida en el servicio (depende de `role`).
        return value

    @field_validator("password")
    @classmethod
    def _password_max_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("La contraseña no puede superar los 72 bytes (≈72 caracteres).")
        return value


class UserLogin(BaseModel):
    email: NormalizedEmailStr
    password: str


class BecomeOwnerRequest(BaseModel):
    declaration_titular: bool
    has_title_or_authorization: bool

    @field_validator("declaration_titular")
    @classmethod
    def _must_declare(cls, value: bool) -> bool:
        if not value:
            raise ValueError(
                "Para publicar tenés que declarar que sos titular o poseedor directo del inmueble."
            )
        return value

    @field_validator("has_title_or_authorization")
    @classmethod
    def _must_have_title(cls, value: bool) -> bool:
        if not value:
            raise ValueError(
                "Sin título de propiedad o autorización para ofrecer el inmueble no podés publicar."
            )
        return value


class ForgotPasswordRequest(BaseModel):
    email: NormalizedEmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _password_max_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("La contraseña no puede superar los 72 bytes (≈72 caracteres).")
        return value


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserAdminUpdate(BaseModel):
    is_active: bool | None = None
    is_staff: bool | None = None


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _password_max_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("La contraseña no puede superar los 72 bytes (≈72 caracteres).")
        return value