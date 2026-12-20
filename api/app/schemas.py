"""Request and response bodies. JSON fields are camelCase (isElective, courseId)."""

import re
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

from app.models import SLUG_PATTERN
from app.security import PASSWORD_MAX, PASSWORD_MIN

Level = Literal["beginner", "intermediate", "advanced"]
CourseSort = Literal["popular", "title"]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class InputModel(ApiModel):
    # an unknown field is an error, not something silently ignored (likes -> 422)
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid", str_strip_whitespace=True
    )


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL_RE.fullmatch(value):
        raise ValueError("Enter a valid e-mail address")
    return value


# stored in lower case: A@x.kz and a@x.kz are the same address (FR-03)
Email = Annotated[str, AfterValidator(_check_email)]
Password = Annotated[
    str,
    StringConstraints(strip_whitespace=False, min_length=PASSWORD_MIN, max_length=PASSWORD_MAX),
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


# ---------- auth ----------


class RegisterIn(InputModel):
    email: Email
    name: Name
    password: Password


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeOut(ApiModel):
    id: int
    email: str
    role: str
    student_id: int | None
    name: str | None


class RegisterOut(ApiModel):
    user: MeOut


# ---------- courses ----------


class CourseOut(ApiModel):
    id: str
    title: str
    description: str
    credits: int
    level: Level
    is_elective: bool
    likes: int
    enrolled_count: int
    lessons_count: int = Field(description="Lessons with a video")
    duration_seconds: int = Field(description="Total duration of the lessons with a video")


class CourseCreate(InputModel):
    id: Annotated[str, Field(min_length=1, max_length=64, pattern=SLUG_PATTERN)]
    title: Annotated[str, Field(min_length=3, max_length=120)]
    description: Annotated[str, Field(max_length=2000)] = ""
    credits: Annotated[int, Field(gt=0, le=60)]
    level: Level
    is_elective: bool = False


class CourseUpdate(InputModel):
    # the id is part of the address and does not change
    title: Annotated[str, Field(min_length=3, max_length=120)]
    description: Annotated[str, Field(max_length=2000)] = ""
    credits: Annotated[int, Field(gt=0, le=60)]
    level: Level
    is_elective: bool = False


class CourseStats(ApiModel):
    total_courses: int
    electives: int
    by_level: dict[str, int]
    total_likes: int
    total_enrollments: int


# ---------- students and enrollments ----------


class StudentOut(ApiModel):
    id: int
    name: str
    email: str


class StudentCreate(InputModel):
    name: Name
    email: Email


class EnrollmentCreate(InputModel):
    course_id: Annotated[str, Field(min_length=1, max_length=64)]
    # a student may leave it out: the owner comes from the token anyway
    student_id: int | None = None


class EnrollmentOut(ApiModel):
    id: int
    student_id: int
    course_id: str
    created_at: datetime


class EnrollmentWithCourse(EnrollmentOut):
    course: CourseOut


class LessonPublic(ApiModel):
    """A lesson in a list, as a guest or a student sees it."""

    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonAdmin(LessonPublic):
    """A lesson as admin sees it: drafts included, with file details (never the file name)."""

    course_id: str
    description: str
    has_video: bool
    video_type: Literal["mp4", "webm"] | None
    video_size: int | None


class LessonDetail(LessonPublic):
    course_id: str
    description: str
    has_video: bool
    video_type: Literal["mp4", "webm"] | None = None
    video_size: int | None = None
    position_seconds: int | None = Field(default=None, description="Where you stopped (students only)")


LessonTitle = Annotated[str, Field(min_length=3, max_length=120)]
Duration = Annotated[int, Field(ge=1, le=21600, description="Seconds, 1 to 21600")]


class LessonCreate(InputModel):
    title: LessonTitle
    description: Annotated[str, Field(max_length=2000)] = ""
    duration_seconds: Duration
    position: Annotated[int, Field(ge=1, le=10000)] | None = None
    is_preview: bool = False


class LessonUpdate(LessonCreate):
    """Position left out (or null) keeps the lesson where it is."""


LessonList = list[LessonAdmin] | list[LessonPublic]


class PositionIn(InputModel):
    position_seconds: Annotated[int, Field(ge=0, le=21600)]


class ProgressIn(InputModel):
    completed: bool


class ProgressOut(ApiModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int = Field(description="Lessons with a video")
    percent: int = Field(ge=0, le=100)
    next_lesson_id: int | None


class LikeOut(ApiModel):
    id: str
    likes: int


class HealthOut(BaseModel):
    status: str


class FieldError(BaseModel):
    field: str
    message: str


class ProblemOut(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    instance: str | None = None
    errors: list[FieldError] | None = None


_ERROR_TEXT = {
    401: "Not signed in, or the token is invalid or expired",
    403: "Signed in, but not allowed",
    404: "Not found",
    409: "Conflict with existing data",
    422: "Invalid data (the errors field lists the fields)",
    413: "The file is too large",
    415: "The file type is not supported",
    416: "The requested range is outside the file",
    429: "Too many requests (see Retry-After)",
    502: "The AI gave an answer that failed validation twice (ai-bad-response)",
    503: "The database or the AI service is unavailable",
}


def problem_responses(*codes: int) -> dict[int | str, dict[str, Any]]:
    """The `responses=` value for a route: documents its Problem Details errors (DOC-05)."""
    return {
        code: {
            "model": ProblemOut,
            "description": _ERROR_TEXT.get(code, "Error"),
            "content": {"application/problem+json": {}},
        }
        for code in codes
    }


# ---------------------------------------------------------------- AI (stage 4)


class RecommendIn(InputModel):
    interests: Annotated[str, StringConstraints(min_length=3, max_length=500)]


class AskIn(InputModel):
    question: Annotated[str, StringConstraints(min_length=3, max_length=500)]


class RecommendationOut(ApiModel):
    course_id: str
    title: str
    reason: str


class RecommendOut(ApiModel):
    recommendations: list[RecommendationOut]
    mode: Literal["mock", "live"]
    model: str


class SearchHit(ApiModel):
    course_id: str
    title: str
    score: float


class AskOut(ApiModel):
    answer: str
    sources: list[SearchHit]
    mode: Literal["mock", "live"]
    model: str | None = Field(description="null when no course matched and the model was not called")
