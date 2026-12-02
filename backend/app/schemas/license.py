from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas._validators import http_url


class LicenseBase(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    url: Optional[str] = Field(None, max_length=1000)
    texto_exibicao: Optional[str] = Field(None, max_length=2000)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return http_url(v)


class LicenseCreate(LicenseBase):
    codigo: str = Field(min_length=1, max_length=50)


class LicenseUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=200)
    url: Optional[str] = Field(None, max_length=1000)
    texto_exibicao: Optional[str] = Field(None, max_length=2000)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return http_url(v)


class LicenseRead(LicenseBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    em_uso: int = 0  # quantas faixas usam
