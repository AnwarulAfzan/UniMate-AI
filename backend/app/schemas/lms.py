from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, HttpUrl


class LMSConnectionCreate(BaseModel):
    lms_type: str = "moodle"
    base_url: str
    token: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    sync_interval_minutes: int = 10


class CourseResponse(BaseModel):
    id: str
    external_course_id: str
    course_name: str
    course_code: Optional[str] = None
    is_monitored: bool

    model_config = ConfigDict(from_attributes=True)


class LMSConnectionResponse(BaseModel):
    id: str
    lms_type: str
    base_url: str
    sync_interval_minutes: int
    is_active: bool
    last_synced_at: Optional[datetime] = None
    courses: List[CourseResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
