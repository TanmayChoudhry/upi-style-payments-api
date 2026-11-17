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

<<<<<<< HEAD
#himanchal side

class MonthlyLimitUpdate(BaseModel):
    new_limit: Decimal = Field(gt=0, description="New maximum monthly allowance")

class BalanceResponse(BaseModel):
    account_number: str
    balance: Decimal
    monthly_allowance: Decimal
    monthly_spent: Decimal
    remaining_this_month: Decimal

class AccountDetailsResponse(BaseModel):
    name: str
    email: str
    phone_number: str
    account_number: str
    upi_id: str
    balance: Decimal
    monthly_allowance: Decimal
    monthly_spent: Decimal
    allowance_month: str
    is_active: bool
    created_at: datetime


# ---------- helpers ----------
def get_active_child(account_number: str) -> child_account:
    child = children_db.get(account_number)
    if not child:
        raise HTTPException(status_code=404, detail="Child account not found")
    if not child.is_active:
        raise HTTPException(status_code=403, detail="Child account is inactive")
    reset_monthly_spent(child)   # apply monthly rollover before reading/writing
    return child


# ---------- endpoints ----------
@app.get("/child/{account_number}/balance", response_model=BalanceResponse)
def check_balance(account_number: str):
    child = get_active_child(account_number)
    return BalanceResponse(
        account_number=child.account_number,
        balance=child.balance,
        monthly_allowance=child.monthly_allowance,
        monthly_spent=child.monthly_spent,
        remaining_this_month=max(child.monthly_allowance - child.monthly_spent, Decimal("0.00")),
    )


@app.get("/child/{account_number}/details", response_model=AccountDetailsResponse)
def show_account_details(account_number: str):
    child = get_active_child(account_number)
    return AccountDetailsResponse(**child.model_dump())


@app.put("/child/{account_number}/monthly-limit")
def change_monthly_limit(
    account_number: str,
    body: MonthlyLimitUpdate,
    x_parent_id: str = Header(..., description="ID of the parent making the change"),
):
    parent = parents_db.get(x_parent_id)
    if not parent or not parent.is_active:
        raise HTTPException(status_code=401, detail="Invalid or inactive parent account")

    child = get_active_child(account_number)

    # only the child's own parent may change the limit
    if child.parent_id != parent.id:
        raise HTTPException(status_code=403, detail="You are not the parent of this account")

    old_limit = child.monthly_allowance
    child.monthly_allowance = body.new_limit

    return {
        "message": "Monthly limit updated",
        "account_number": child.account_number,
        "old_limit": old_limit,
        "new_limit": child.monthly_allowance,
        "monthly_spent": child.monthly_spent,
    }
#end of himanchal side



=======
>>>>>>> 83eeb86bc7c858cd4f6c8eec1e39edceaaed2224
