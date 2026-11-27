from pydantic import BaseModel, Field, HttpUrl, field_validator


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    phone: str | None = Field(default=None, max_length=40)
    university: str | None = Field(default=None, max_length=180)
    degree: str | None = Field(default=None, max_length=180)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    target_roles: list[str] | None = Field(default=None, max_length=8)
    skills: str | None = Field(default=None, max_length=1000)
    experience: str | None = Field(default=None, max_length=1000)
    linkedin_url: HttpUrl | None = None
    github_url: HttpUrl | None = None
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("target_roles")
    @classmethod
    def normalize_target_roles(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized: list[str] = []
        seen: set[str] = set()
        for raw_role in value:
            role = raw_role.strip()
            if not role:
                continue
            if len(role) > 120:
                raise ValueError("Each target role must be 120 characters or fewer")
            key = role.casefold()
            if key not in seen:
                normalized.append(role)
                seen.add(key)
        return normalized

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError("Name cannot be empty")
        return value.strip()

    @field_validator("phone", "university", "degree", "skills", "experience", "bio")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None
