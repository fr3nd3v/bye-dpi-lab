import ipaddress
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

PROVIDERS = {
    "Cloudflare": ("1.1.1.1", "cloudflare-dns.com"),
    "Google": ("8.8.8.8", "dns.google"),
    "Quad9": ("9.9.9.9", "dns.quad9.net"),
    "AdGuard": ("94.140.14.14", "dns.adguard-dns.com"),
    "OpenDNS": ("208.67.222.222", "doh.opendns.com"),
}
SERVERS = [
    "System",
    *PROVIDERS,
    *(f"DoH/{k}" for k in PROVIDERS),
    *(f"DoT/{k}" for k in PROVIDERS if k != "OpenDNS"),
]


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    mode: Literal[
        "Quick", "Random", "Smart", "Genetic", "Continuous", "Manual", "DNS"
    ] = "Quick"
    dns: list[str] = Field(
        default=["System", "Cloudflare"], min_length=1, max_length=20
    )
    ipv6: bool = False
    depth: Literal["tls", "video"] = "video"
    video: str = Field(default="aqz-KE-bpKQ", pattern=r"^[a-zA-Z0-9_-]{11}$")
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    count: int = Field(default=48, ge=1, le=1000)
    generations: int = Field(default=5, ge=1, le=100)
    population: int = Field(default=6, ge=2, le=40)
    mutation: float = Field(default=0.25, ge=0, le=1)
    elite: int = Field(default=1, ge=1, le=10)
    patience: int = Field(default=3, ge=1, le=100)
    minimum: int = Field(default=1, ge=1, le=128)
    maximum: int = Field(default=8, ge=1, le=128)
    complexity: int = Field(default=2, ge=1, le=2)
    workers: int = Field(default=2, ge=1, le=3)
    timeout: int = Field(default=20, ge=3, le=90)
    retries: int = Field(default=0, ge=0, le=2)
    repeats: int = Field(default=2, ge=1, le=5)
    delay: float = Field(default=1, ge=0.5, le=60)
    budget: int = Field(default=200, ge=1, le=5000)
    cpu: int = Field(default=95, ge=20, le=100)
    ram: int = Field(default=90, ge=20, le=100)
    target: int = Field(default=95, ge=1, le=100)
    weights: list[int] = Field(default=[30, 30, 20, 15, 5], min_length=5, max_length=5)
    initial: list[str] = Field(default=[], max_length=1000)
    days: int = Field(default=30, ge=1, le=3650)

    @model_validator(mode="after")
    def check(self):
        if self.minimum > self.maximum or self.elite >= self.population:
            raise ValueError("Check offset range and elite < population")
        if min(self.weights) < 0 or sum(self.weights) != 100:
            raise ValueError("Weights must sum to 100")
        if any(len(s) > 120 for s in self.initial):
            raise ValueError("Profile too long")
        if self.mode == "Manual" and len(self.initial) != 1:
            raise ValueError("Select one configuration")
        for server in self.dns:
            if server not in SERVERS:
                ip = ipaddress.ip_address(server)
                if not ip.is_global or ip.is_multicast:
                    raise ValueError("Use a public DNS address")
        self.dns = list(dict.fromkeys(self.dns))
        return self
