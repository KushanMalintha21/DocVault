from fastapi import APIRouter

from app.api.v1 import admin_users, me
from app.schemas.problem import problem_responses

# Every authenticated route can answer 401 and 403.
api_router = APIRouter(responses=problem_responses(401, 403))
api_router.include_router(me.router)
api_router.include_router(admin_users.router)
