from fastapi import APIRouter

from app.api.v1 import admin_users, me

api_router = APIRouter()
api_router.include_router(me.router)
api_router.include_router(admin_users.router)
