"""Business settings: paise, basis points (100 = 1%), seconds/minutes."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

Percent = Annotated[int, Field(ge=0, le=100)]
BasisPoints = Annotated[int, Field(ge=0, le=10000)]


class MarketplaceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    commission_bps: BasisPoints = 1500
    tax_bps: int = Field(default=0, ge=0, le=0)
    min_hourly_paise: int = Field(default=500, ge=1, le=1000000)
    max_hourly_paise: int = Field(default=50000, ge=1, le=1000000)
    min_booking_minutes: int = Field(default=30, ge=1, le=1440)
    hold_minutes: int = Field(default=10, ge=1, le=60)
    default_radius_m: int = Field(default=1000, ge=50, le=50000)
    default_rating_tenths: int = Field(default=30, ge=0, le=50)
    distance_weight: Percent = 40
    price_weight: Percent = 30
    rating_weight: Percent = 20
    verified_weight: Percent = 10
    cancellation_full_minutes: int = Field(default=120, ge=0, le=10080)
    cancellation_partial_bps: BasisPoints = 5000
    overstay_multiplier_bps: int = Field(default=15000, ge=10000, le=100000)
    overstay_grace_minutes: int = Field(default=0, ge=0, le=120)
    overstay_rounding_minutes: int = Field(default=15, ge=1, le=60)
    no_show_minutes: int = Field(default=15, ge=1, le=1440)
    otp_max_attempts: int = Field(default=5, ge=1, le=20)
    low_utilisation_percent: Percent = 60

    @model_validator(mode="after")
    def consistent_rules(self):
        if self.min_hourly_paise > self.max_hourly_paise:
            raise ValueError("Minimum hourly price cannot exceed maximum.")
        if self.distance_weight + self.price_weight + self.rating_weight + self.verified_weight != 100:
            raise ValueError("Ranking weights must total 100.")
        return self
