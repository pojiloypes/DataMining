from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator, model_validator


class Observation(BaseModel):
    observation_id: str = Field(min_length=3)
    location_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    observed_at: datetime
    temperature_max: float = Field(ge=-90, le=60, allow_inf_nan=False)
    temperature_min: float = Field(ge=-90, le=60, allow_inf_nan=False)
    precipitation: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    humidity: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    source: str = Field(min_length=1)
    source_url: str
    parser_version: str = Field(min_length=1)
    collected_at: datetime

    @field_validator("observed_at", "collected_at")
    @classmethod
    def utc_dates(cls, value):
        if value.tzinfo is None:
            raise ValueError("У даты нет часового пояса")
        return value.astimezone(timezone.utc)

    @field_validator("source_url")
    @classmethod
    def http_url(cls, value):
        if not value.startswith(("http://", "https://")):
            raise ValueError("Нужен HTTP(S) URL")
        return value

    @model_validator(mode="after")
    def temperature_order(self):
        if self.temperature_max < self.temperature_min:
            raise ValueError("Максимум температуры меньше минимума")
        if self.observed_at > self.collected_at:
            raise ValueError("Наблюдение позже сбора")
        return self
