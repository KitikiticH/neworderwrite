from aiogram import Router

from handlers import admin, purchase, user

router = Router()

router.include_router(user.router)
router.include_router(purchase.router)
router.include_router(admin.auth_router)
router.include_router(admin.router)
router.include_router(user.fallback_router)
