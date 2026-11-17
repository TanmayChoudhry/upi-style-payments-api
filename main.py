import json
import os
from decimal import Decimal
from datetime import datetime
from typing import Literal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, model_validator

app = FastAPI(
    title="UPI Payment API",
    description="A simulated UPI system for parent and child accounts, allowances, payments and transaction management.",
    version="1.0"
)

class parent_account(BaseModel):
    id: str 
    name: str = Field(description="Parent's Full Name")
    email: str = Field(description="Parent's Registered Email Address")
    phone_number: str = Field(description="Parent's Phone Number")
    account_number: str = Field(description="Unique Parent Account Number")
    upi_id: str = ""
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)
    balance: Decimal = Field(description="Parent's Account Balance", default=Decimal("0.00"))
    @model_validator(mode="after")
    def generate_upi_id(self):
        self.upi_id = f"{self.name.lower().replace(' ','')}@{self.account_number}.upi"
        return self

class child_account(BaseModel):
    id: int
    parent_id: int
    name: str = Field(description="Child's Full Name")
    email: str = Field(description="Child's Registered Email Address")
    phone_number: str = Field(description="Child's Phone Number")
    account_number: str = Field(description="Unique Child Account Number")
    upi_id: str = ""
    balance: Decimal = Decimal("0.00")
    monthly_allowance: Decimal = Field(
        default=Decimal("0.00"),
        description="Monthly Allowance Set By Parent"
    )
    monthly_spent: Decimal = Decimal("0.00")
    allowance_month: datetime = Field(default_factory=lambda: datetime.now().strftime("%Y-%m"))
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)
    @model_validator(mode="after")
    def update_values(self):
        self.upi_id = f"{self.name.lower().replace(' ','')}@{self.account_number}.upi"
        return self

class bank(BaseModel):
    id: int
    employee_id: str
    password: str
    employee_name: str
    email: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)

class transaction(BaseModel):
    id: int
    sender: str
    receiver: str
    mode: Literal["PHONE", "ACCOUNT", "QR"]
    amount: Decimal = Field(default=Decimal("0.00"), gt=0)
    status: Literal["Success", "Failed"] = "Success"
    transaction_on: datetime = Field(default_factory=datetime.now)

def reset_monthly(child):
    current_month = datetime.now().strftime("%Y-%m")
    if (child.allowance_month != current_month):
        child.monthly_spent = Decimal("0.00")

        if (child.monthly_allowance>parent_account.balance):
            raise HTTPException(status_code=400, detail="Parent's balance is insufficient to provide the monthly allowance.")
        child.balance += child.monthly_allowance
        parent_account.balance -= child.monthly_allowance
        child.allowance_month = current_month

