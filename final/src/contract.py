from datetime import datetime
import re
from pydantic import BaseModel, Field, field_validator

class Country(BaseModel):
    code: str
    name: str
    capital: str
    area_km2: float = Field(gt=0)
    html_population: int = Field(ge=0)
    source: str
    collected_at: datetime
    parser_version: str

    @field_validator('code')
    @classmethod
    def valid_code(cls, value):
        if not re.fullmatch('[A-Z]{2}', value):
            raise ValueError('Нужен двухбуквенный код страны')
        return value

    @field_validator('name')
    @classmethod
    def valid_name(cls, value):
        value = ' '.join(value.split())
        if not value:
            raise ValueError('Пустое название')
        return value

class Observation(BaseModel):
    code: str = Field(pattern='^[A-Z]{2}$')
    year: int = Field(ge=2015, le=2024)
    indicator: str
    value: float = Field(gt=0, allow_inf_nan=False)
    source: str
    collected_at: datetime
    parser_version: str

    @field_validator('indicator')
    @classmethod
    def valid_indicator(cls, value):
        if value not in ['population', 'gdp_per_capita']:
            raise ValueError('Неизвестный показатель')
        return value
