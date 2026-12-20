"""FastAPI application: REST + GraphQL over one service layer."""

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.gql.schema import graphql_router
from app.middleware import SqlQueryCounterMiddleware
from app.problems import install_problem_handlers
from app.routers import ai, auth, courses, features, health, lessons, realtime, students

logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

docs_on = not settings.is_production  # SEC-11: no /docs, /redoc, /openapi.json in production

app = FastAPI(
    title="Studium Course Catalog API",
    version="1.0.0",
    description="Courses, students, enrollments; REST and GraphQL. Errors are Problem Details.",
    docs_url="/docs" if docs_on else None,
    redoc_url="/redoc" if docs_on else None,
    openapi_url="/openapi.json" if docs_on else None,
)

install_problem_handlers(app)

# SEC-08: one exact origin, no cookies, only the methods and headers we need
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count", "X-SQL-Queries"],
    max_age=600,
)
app.add_middleware(SqlQueryCounterMiddleware)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(courses.router)
app.include_router(students.router)
app.include_router(lessons.router)
app.include_router(realtime.router)
app.include_router(features.router)
app.include_router(ai.router)
app.include_router(graphql_router, prefix="/graphql", tags=["graphql"])
