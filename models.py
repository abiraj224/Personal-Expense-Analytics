
from pydantic import BaseModel, Field
from datetime import date
from decimal import Decimal


class User(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(pattern=r"^[0-9]{10,15}$")


class Expense(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0)
    category: str = Field(min_length=1, max_length=50)
    expense_date: date
    description: str = Field(default="", max_length=255)
