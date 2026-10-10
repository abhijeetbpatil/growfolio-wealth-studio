import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class SalesKpis(BaseModel):
    revenue: Decimal
    orders: int
    customers: int
    items_sold: int
    average_order: Decimal
    coupon_discounts: Decimal


class DayRevenue(BaseModel):
    day: date
    revenue: Decimal
    orders: int


class RecommendationSales(BaseModel):
    recommendation_id: uuid.UUID
    title: str
    units: int
    revenue: Decimal


class SalesReport(BaseModel):
    start: date
    end: date
    kpis: SalesKpis
    by_day: list[DayRevenue]
    """Every day in the range, zero-filled."""
    by_recommendation: list[RecommendationSales]
    """Best sellers first."""


class SaleRow(BaseModel):
    order_id: uuid.UUID
    reference: str
    created_at: datetime
    email: str
    first_name: str
    last_name: str
    items: int
    coupon_code: str | None
    total: Decimal


class SalePage(BaseModel):
    items: list[SaleRow]
    total: int
