"""Single place that imports every ORM model (for Alembic) and every router (for the app)."""

from fastapi import APIRouter

from app.modules.ai.api.router import admin_router as admin_ai_router
from app.modules.ai.api.router import router as ai_router
from app.modules.ai.infrastructure.models import (
    AIEvent,
    AIExplanation,
    AIFeatureSetting,
    AIInsight,
    AIProposal,
    AISettings,
    AIUsage,
    ChatMessage,
    Conversation,
)
from app.modules.calculators.api.router import plans_router
from app.modules.calculators.api.router import router as calculators_router
from app.modules.calculators.infrastructure.models import SavedPlan
from app.modules.content.api.router import admin_router as admin_content_router
from app.modules.content.api.router import router as content_router
from app.modules.content.infrastructure.models import BlogPost, Faq, HelpQuestion
from app.modules.dashboard.api.router import router as dashboard_router
from app.modules.inbox.api.router import router as inbox_router
from app.modules.inbox.infrastructure.models import InboxSettings, Notification
from app.modules.marketplace.api.router import admin_router as admin_marketplace_router
from app.modules.marketplace.api.router import router as marketplace_router
from app.modules.marketplace.api.router import sales_router
from app.modules.marketplace.infrastructure.models import (
    CartItem,
    Coupon,
    CouponRedemption,
    Order,
    OrderItem,
    Recommendation,
    RecommendationType,
)
from app.modules.profile.api.router import router as profile_router
from app.modules.profile.infrastructure.models import UserProfile
from app.modules.tax_planner.api.router import router as tax_router
from app.modules.tax_planner.infrastructure.models import TaxPlan
from app.modules.wallet.api.router import admin_router as admin_wallets_router
from app.modules.wallet.api.router import router as wallet_router
from app.modules.wallet.infrastructure.models import Wallet, WalletEntry
from app.modules.wealth.api.router import goals_router, insurance_router, net_worth_router, portfolio_router
from app.modules.wealth.infrastructure.models import (
    Goal,
    Holding,
    InsurancePolicy,
    NetWorthItem,
    NetWorthSnapshot,
)
from app.platform.audit.models import AuditLog
from app.platform.audit.router import router as admin_audit_router
from app.platform.identity.admin_router import router as admin_users_router
from app.platform.identity.models import AppRole, PasswordResetToken, RefreshToken, RolePermission, User
from app.platform.identity.roles_router import router as admin_roles_router
from app.platform.identity.router import router as auth_router
from app.platform.tenancy.admin_router import router as admin_tenants_router
from app.platform.tenancy.models import Tenant

__all__ = [
    "AIEvent",
    "AIExplanation",
    "AIFeatureSetting",
    "AIInsight",
    "AIProposal",
    "AISettings",
    "AIUsage",
    "AppRole",
    "AuditLog",
    "BlogPost",
    "CartItem",
    "ChatMessage",
    "Conversation",
    "Coupon",
    "CouponRedemption",
    "Faq",
    "Goal",
    "HelpQuestion",
    "Holding",
    "InboxSettings",
    "InsurancePolicy",
    "NetWorthItem",
    "NetWorthSnapshot",
    "Notification",
    "Order",
    "OrderItem",
    "PasswordResetToken",
    "Recommendation",
    "RecommendationType",
    "RefreshToken",
    "RolePermission",
    "SavedPlan",
    "TaxPlan",
    "Tenant",
    "User",
    "UserProfile",
    "Wallet",
    "WalletEntry",
]

ROUTERS: list[APIRouter] = [
    auth_router,
    admin_users_router,
    admin_roles_router,
    profile_router,
    calculators_router,
    plans_router,
    net_worth_router,
    portfolio_router,
    goals_router,
    insurance_router,
    tax_router,
    dashboard_router,
    inbox_router,
    ai_router,
    admin_ai_router,
    admin_tenants_router,
    wallet_router,
    admin_wallets_router,
    marketplace_router,
    admin_marketplace_router,
    sales_router,
    content_router,
    admin_content_router,
    admin_audit_router,
]
