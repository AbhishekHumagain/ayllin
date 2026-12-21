from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Login(BaseModel):
    username: str = Field(max_length=128)
    password: str = Field(max_length=1024)


class Priority(BaseModel):
    title: str
    source: str
    reason: str


class Task(BaseModel):
    id: str
    kind: str
    state: str
    scheduled_at: float
    started_at: Optional[float]
    finished_at: Optional[float]
    attempts: int
    result: Optional[dict]
    error: Optional[str]


class Status(BaseModel):
    name: str = "Ayllin"
    mode: str = "demo"
    generated_at: float
    worker_heartbeat: Optional[float]
    worker_healthy: bool
    priorities: List[Priority]
    tasks: List[Task]
    integrations: dict


class AccessTokenConnection(BaseModel):
    token: str = Field(min_length=1, max_length=4096, pattern=r"^\S+$")


class DiscordSettings(BaseModel):
    webhook_url: str = Field(min_length=1, max_length=512)
    enabled: bool = True


class VoiceQuestion(BaseModel):
    language: Literal["en-US", "ne-NP"] = "en-US"
    query: str = Field(min_length=1, max_length=300, pattern=r".*\S.*")


class VoiceAnswer(BaseModel):
    language: Literal["en-US", "ne-NP"] = "en-US"
    topic: str
    answer: str
    action: Optional[Literal["netryxa_project"]] = None
    generated_at: Optional[float] = None
    read_only: bool = True


class SpeechText(BaseModel):
    text: str = Field(min_length=1, max_length=1500, pattern=r".*\S.*")


class ConnectionImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credentials: dict[Literal["gmail", "linkedin"], dict] = Field(min_length=1, max_length=2)
    profile: Optional[dict] = None


class NetryxaProject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_name: str = Field(min_length=2, max_length=50)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=2000, pattern=r".*\S.*")


class MemoryNote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=300, pattern=r".*\S.*")
