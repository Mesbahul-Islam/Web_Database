from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import date, datetime

class UserBase(BaseModel):
    username: str
    role_name: str

class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)

class User(UserBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

class UserUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
