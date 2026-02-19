from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import uuid

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    username: str
    password_hash: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    created_at: datetime

class Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    language: str
    code: str
    stdin: Optional[str] = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ProjectCreate(BaseModel):
    name: str
    language: str
    code: str = ""
    stdin: Optional[str] = ""

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    language: Optional[str] = None
    code: Optional[str] = None
    stdin: Optional[str] = None

class CodeExecutionRequest(BaseModel):
    source_code: str
    language: str
    stdin: Optional[str] = None
    cpu_time_limit: Optional[float] = 5.0
    memory_limit: Optional[int] = 128000

class CodeExecutionResult(BaseModel):
    token: str
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    compile_output: Optional[str] = None
    time: Optional[float] = None
    memory: Optional[int] = None
    status: dict
    exit_code: Optional[int] = None

class AIAssistantRequest(BaseModel):
    message: str
    code_context: Optional[str] = None
    language: Optional[str] = None

class RoomMessage(BaseModel):
    room_id: str
    user_id: str
    username: str
    message_type: str
    data: Any