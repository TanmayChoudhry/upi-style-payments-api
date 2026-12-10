import json
import os
from decimal import Decimal
from datetime import datetime, date, timedelta
from typing import Literal
from fastapi import FastAPI, Header, HTTPException, status, Response
from pydantic import BaseModel, Field, model_validator

app = FastAPI(
    title="UPI Payment API",
    description="A simulated UPI system for parent and child accounts, allowances, payments and transaction management.",
    version="1.0"
)

PARENT_DB = "parent_db.json"
CHILD_DB = "child_db.json"

# region Models

class parent_account(BaseModel):
    name: str = Field(description="Parent's Full Name")
    email: str = Field(description="Parent's Registered Email Address")
    phone_number: str = Field(description="Parent's Phone Number", min_length=10, max_length=10)
    account_number: str = Field(description="Unique Parent Account Number", min_length=12, max_length=14)
    upi_id: str = ""
    parent_id: int
    is_active: bool = True
    pin: int = Field(description="4-digit PIN for the child account", ge=1000, le=9999)
    created_at: str = Field(default_factory=datetime.now)
    balance: Decimal = Decimal("0.00")
    @model_validator(mode="after")
    def generate_upi_id(self):
        self.upi_id = f"{self.phone_number}@upi"
        return self
    whitelist_requested: bool = False
    whitelisted: bool = False

class child_account(BaseModel):
    child_id: int
    parent_id: int
    name: str = Field(description="Child's Full Name")
    email: str = Field(description="Child's Registered Email Address")
    phone_number: str = Field(description="Child's Phone Number", min_length=10, max_length=10)
    upi_id: str 
    balance: Decimal = Decimal("0.00")
    monthly_allowance: Decimal = Field(
        default=Decimal("0.00"),
        description="Monthly Allowance Set By Parent"
    )
    monthly_spent: Decimal = Decimal("0.00")
    allowance_month: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m"))
    pin: int = Field(description="4-digit PIN for the child account", ge=1000, le=9999)
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)

class bank(BaseModel):
    id: int
    employee_id: str
    password: str
    employee_name: str
    email: str
    is_active: bool = True

class transaction(BaseModel):
    transaction_id: int
    sender_upi_id: str
    receiver_upi_id: str
    sender: str
    receiver: str
    amount: Decimal = Field(default=Decimal("0.00"), gt=0)
    transaction_on: datetime = Field(default_factory=datetime.now)
    status: Literal["Success","Failed"] = "Success"

class TransactionOut(BaseModel):
    """One line of a transaction history, seen from the asking account."""
    direction: str          # DEBIT = money went out, CREDIT = money came in
    other_party: str        # the name of the person on the other side
    amount: Decimal
    type: str               # PAYMENT or POCKET_MONEY
    status: str
    transaction_on: str

# region Helper Functions

#
def reset_monthly(child):
    current_month = datetime.now().strftime("%Y-%m")
    for account in load_data(PARENT_DB):
        if account["parent_id"] == child["parent_id"]:
            parent = account
    if (child["allowance_month"] != current_month):
        child["monthly_spent"] = Decimal("0.00")

        if (child["monthly_allowance"] > parent["balance"]):
            raise HTTPException(status_code=400, detail="Parent's balance is insufficient to provide the monthly allowance.")
        child["balance"] += child["monthly_allowance"]
        parent_account["balance"] -= child["monthly_allowance"]
        child["allowance_month"] = current_month

def save_data(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=3, ensure_ascii=False)

def load_data(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data if data else []

def pick_today(today):
    """Today's date, unless the caller asked us to pretend it is another day."""
    if today is None:
        return date.today()
    return today

def find_child(children, upi_id):
    """Return the child with this UPI id, or stop with 404."""
    for child in children:
        if child["upi_id"] == upi_id:
            return child
    raise HTTPException(status_code=404, detail="Account not found")

def find_parent(parents, parent_id):
    """Return the parent with this id, or None if there is no such parent."""
    for parent in parents:
        if parent["parent_id"] == parent_id:
            return parent
    return None

def is_last_day_of_month(day):
    """True if tomorrow is in a different month, i.e. today is the last day."""
    tomorrow = day + timedelta(days=1)
    return tomorrow.month != day.month

def check_role(x_role, allowed):
    """Stop the request unless the X-Role header is one of the allowed roles."""
    if x_role not in allowed:
        raise HTTPException(status_code=403, detail="Not allowed")
##

@app.get("/")
def read_root():
    return {"message": "Welcome to the UPI Payment API! Visit /docs for API documentation."}
##
# region Ayansh Side
@app.post("/add_parent", 
          summary="Create Parent Account", 
          tags=["Parents"], 
          status_code=status.HTTP_201_CREATED)
def add_parent_account(parent_name: str, 
                parent_email: str, 
                parent_phone_number: str, 
                parent_account_number: str, 
                parent_pin: int, 
                balance_amt: Decimal):
    parent_data = load_data(PARENT_DB)
    if any(p["account_number"] == parent_account_number for p in parent_data):
        raise HTTPException(status_code=409,detail="Account number already exists")
    p_id = max([p["parent_id"] for p in parent_data], default = 0)+1 if parent_data else 1
    parent = parent_account(
        name= parent_name,
        email= parent_email,
        phone_number= parent_phone_number,
        account_number= parent_account_number,
        balance= balance_amt,
        parent_id= p_id,
        pin= parent_pin
    )
    parent_data.append(parent.model_dump(mode="json"))
    save_data(PARENT_DB, parent_data)
    return Response(status_code=status.HTTP_201_CREATED)

@app.put("/update_parent", 
         summary="Update account details", 
         tags=["Parents"], 
         status_code=status.HTTP_204_NO_CONTENT)
def update_parent_account_details(parent_account_number: str, 
                   pin: int, 
                   new_name: str | None = None, 
                   new_phone: str | None = None, 
                   new_email: str | None = None):
    parent_data = load_data(PARENT_DB)
    for existing in parent_data:
        if existing["account_number"] == parent_account_number and existing["pin"] == pin:
            if new_name is not None:
                existing["name"] = new_name
            if new_email is not None:
                existing["email"] = new_email
            if new_phone is not None:
                existing["phone_number"] = new_phone
                existing["upi_id"] = f"{existing["phone_number"]}@upi"
            save_data(PARENT_DB, parent_data)
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(status_code=404, detail="Parent account not found")         
               
@app.post("/add_child", 
          summary="Create a child account", 
          tags=["Parents"], 
          status_code=status.HTTP_201_CREATED)
def add_child_account(parent_account_number: str, 
                parent_pin: int, 
                child_name: str, 
                child_phone_number: str,
                child_email: str,  
                balance_amt: Decimal, 
                child_pin: int):
    parent_data = load_data(PARENT_DB)
    child_data = load_data(CHILD_DB)
    for p in parent_data:
        if p["account_number"] == parent_account_number and p["pin"] == parent_pin:
            parent = p
            break
    else:
        raise HTTPException(status_code=404,detail="Parent account not found")
    if balance_amt > Decimal(parent["balance"]):
        raise HTTPException(status_code=400,detail="Insufficient balance in parent's account")
    c_id = max([p["child_id"] for p in child_data], default = 0)+1 if child_data else 1
    child = child_account(
        name= child_name,
        parent_id= parent["parent_id"],
        child_id= c_id,
        pin= child_pin,
        phone_number= child_phone_number,
        email= child_email,
        balance= balance_amt,
        monthly_allowance= balance_amt,
        upi_id= f"{child_phone_number}@upi"
    )
    child_data.append(child.model_dump(mode="json"))
    save_data(CHILD_DB, child_data)
    parent["balance"] = str(Decimal(parent["balance"]) - balance_amt)
    save_data(PARENT_DB, parent_data)
    return Response(status_code=status.HTTP_201_CREATED)

@app.put("/update_children", 
         summary="Update account details", 
         tags=["Child"], 
         status_code=status.HTTP_204_NO_CONTENT)
def update_child_account_details(parent_account_number: str, 
                   child_pin: int, 
                   child_new_name: str | None = None, 
                   child_new_phone_number: str | None = None, 
                   child_new_email: str | None = None):
    parent_data = load_data(PARENT_DB)
    child_data = load_data(CHILD_DB)
    for account in parent_data:
        if account["account_number"] == parent_account_number:
            parent = account
            break
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")  
    for existing in child_data:
        if existing["parent_id"] == parent["parent_id"] and existing["pin"] == child_pin:
            if child_new_name is not None:
                existing["name"] = child_new_name
            if child_new_email is not None:
                existing["email"] = child_new_email
            if child_new_phone_number is not None:
                existing["phone_number"] = child_new_phone_number
                existing["upi_id"] = f"{existing["phone_number"]}@upi"
            save_data(CHILD_DB, child_data)
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(status_code=404, detail="Child account not found")

# region Vatsal Side 
@app.post("/transaction", 
          summary="Make a transaction",
          tags=["Transactions"], 
          status_code=status.HTTP_201_CREATED)
def make_transaction(sender_upi_id: str, 
                     receiver_upi_id: str, 
                     amount: Decimal, 
                     sender_pin: int):
    if amount <= 0:
        raise HTTPException(status_code=400,detail="Transaction amount must be greater than zero")
    sender_account = None
    receiver_account = None
    # Find sender and receiver accounts
    children_db = load_data(CHILD_DB)
    for child in children_db:
        if child["upi_id"] == sender_upi_id:
            sender_account = child
        if child["upi_id"] == receiver_upi_id:
            receiver_account = child
    if not sender_account or not receiver_account:
        raise HTTPException(status_code=404, detail="Sender or Receiver account not found")
    if Decimal(sender_account["balance"]) < amount:
        raise HTTPException(status_code=400, detail="Insufficient balance in sender's account")
    if sender_account["pin"] != sender_pin:
        raise HTTPException(status_code=403, detail="Invalid PIN for sender's account") 
    if not sender_account["is_active"] or not receiver_account["is_active"]:
        raise HTTPException(status_code=403, detail="Sender or Receiver account is inactive")
    # Perform the transaction
    sender_account["balance"] = str(Decimal(sender_account["balance"]) - amount)
    receiver_account["balance"] = str(Decimal(receiver_account["balance"]) + amount)
    # Update monthly spent for the sender
    sender_account["monthly_spent"] = str(Decimal(sender_account["monthly_spent"]) + amount)
    save_data(CHILD_DB, children_db)

    # Log the transaction
    transactions_db = load_data("transactions_db.json")
    t_id = max([t["transaction_id"] for t in transactions_db], default=0)+1 if transactions_db else 1
    transaction_data = transaction(
        sender_upi_id= sender_upi_id,
        receiver_upi_id= receiver_upi_id,
        sender= sender_account["name"],
        receiver= receiver_account["name"],
        amount= amount,
        transaction_id= t_id
    )
    transactions_db.append(transaction_data.model_dump(mode="json"))
    save_data("transactions_db.json", transactions_db)
    return {"message": "Transaction successful", "transaction_id": f"{t_id:06d}"}

# region Tanmay Side
# Delete a Parent Account and All Connected Child Accounts from the Database:
@app.delete(
        "/delete/parent_account", 
        status_code = status.HTTP_204_NO_CONTENT, 
        tags = ["Parents"], 
        summary = "Delete an account (parent & connected child accounts)")
def delete_parent_account(parent_account_number: str, pin: int):
    parent_accounts = load_data(PARENT_DB)
    child_accounts = load_data(CHILD_DB)
    if not(parent_accounts) or not any(p["account_number"] == parent_account_number for p in parent_accounts):
        raise HTTPException(status_code=404, detail="Account not found")
    for account in parent_accounts:
        if (account["account_number"] == parent_account_number and account["pin"] == pin):
            parent_account = account
            parent_accounts.remove(parent_account)
            break
    else:
        raise HTTPException(status_code=401, detail="Incorrect pin")
    if (child_accounts):
        child_accounts = [account for account in child_accounts if account["parent_id"] != parent_account["parent_id"]]
    else:
        child_accounts = []
    save_data(PARENT_DB, parent_accounts)
    save_data(CHILD_DB, child_accounts)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# Delete a Child Account from the Database:
@app.delete(
        "/delete/child_account", 
        status_code = status.HTTP_204_NO_CONTENT, 
        tags = ["Child"], 
        summary = "Delete an account (child)")
def delete_child_account(parent_account_number: str, pin: int, upi_id: str):
    parent_accounts = load_data(PARENT_DB)
    child_accounts = load_data(CHILD_DB)
    if (not(parent_accounts) or not(child_accounts)) or not any(p["account_number"] == parent_account_number for p in parent_accounts) or not any(c["upi_id"] == upi_id for c in child_accounts):
        raise HTTPException(status_code=404, detail="Account not found")
    for account in parent_accounts:
        if (account["account_number"] == parent_account_number):
            parent = account
            break
    for account in child_accounts:
        if (account["pin"] == pin and parent["parent_id"] == account["parent_id"] and account["upi_id"] == upi_id):
            child_accounts.remove(account)
            break
    else:
        raise HTTPException(status_code=404, detail="Account not found")
    save_data(CHILD_DB, child_accounts)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

# region Rahul Side
# ---------- SETTINGS (paste after load_data / save_data) ----------
POCKET_MONEY = Decimal("5000.00")     # rupees credited to every student at the end of each month

# ---------- transaction history ----------
@app.get("/transactions/history", 
         response_model=list[TransactionOut], 
         summary="Transaction history of one child account",
         tags=["Transactions"])
def transaction_history(upi_id: str, 
                        pin: int,
                        status: Literal["Success", "Failed"] | None = None):
    children = load_data(CHILD_DB)
    transactions = load_data("transactions_db.json")

    child = find_child(children, upi_id)                # 404 if unknown
    if child["pin"] != pin:
        raise HTTPException(status_code=403, detail="Invalid PIN")

    result = []
    for record in transactions:
        # keep only the transactions where this account is the sender or the receiver
        if record["sender_upi_id"] != upi_id and record["receiver_upi_id"] != upi_id:
            continue
        if status is not None and record["status"] != status:
            continue

        if record["sender_upi_id"] == upi_id:
            direction = "DEBIT"
            other_party = record["receiver"]
        else:
            direction = "CREDIT"
            other_party = record["sender"]

        entry = {"direction": direction, "other_party": other_party,
                 "amount": record["amount"], "type": "PAYMENT",
                 "status": record["status"], "transaction_on": record["transaction_on"]}
        result.append(entry)
    return result                                       # oldest first, as saved in the file

# ---------- pocket money ----------
@app.post("/pocket-money", 
          summary="Credit the monthly pocket money to every student (bank)",
          tags=["Pocket Money"]
          )
def give_pocket_money(x_role: str | None = Header(default=None),
                      today: date | None = None,
                      child_upi_id: str | None = None):
    children = load_data(CHILD_DB)
    for child in children:
        if child["upi_id"] == child_upi_id:
            account = child
            break
    else:
        raise HTTPException(status_code=404, detail="Child account not found")

    if account["is_active"] == False:
        raise HTTPException(status_code=403, detail="Child account is inactive")
    
    this_month = datetime.now().strftime("%Y-%m")                  # for example "2026-11"
    if this_month != account["allowance_month"]:
        reset_monthly(account)
        save_data(CHILD_DB, children)
        return "Pocket money credited successfully"
    else:
        return "Pocket money already credited for this month"
    
# region Child Functions
@app.get("/child/balance", tags=["Child"])
def check_balance(upi_id: str, pin: int):
    child_accounts = load_data("child_db.json")

    if not child_accounts:
        raise HTTPException(status_code=404,detail="No child accounts found")
    for child in child_accounts:
        if child["upi_id"] == upi_id:
            if child["pin"] == pin:
                return {
                    "name": child["name"],
                    "upi_id": child["upi_id"],
                    "balance": child["balance"]
                }
            else:
                raise HTTPException(status_code=403,detail="Invalid pin")
    raise HTTPException(status_code=404,detail="Child account not found")
    
@app.get("/child/account", tags=["Child"])
def account_details(upi_id: str, pin: int):
    child_accounts = load_data("child_db.json")
    if not child_accounts:
        raise HTTPException(status_code=404,detail="No child accounts found")
    for child in child_accounts:
        if child["upi_id"] == upi_id:
            if child["pin"] == pin:
                return {
                    "parent_id": child["parent_id"],
                    "name": child["name"],
                    "email": child["email"],
                    "phone_number": child["phone_number"],
                    "upi_id": child["upi_id"],
                    "balance": child["balance"],
                    "monthly_allowance": child["monthly_allowance"],
                    "monthly_spent": child["monthly_spent"],
                    "is_active": child["is_active"],
                    "created_at": child["created_at"]
                }
            else:
                raise HTTPException(status_code=403,detail="Invalid pin")
    raise HTTPException(
        status_code=404,
        detail="Child account not found"
    )
    
@app.put("/child/monthly-limit", tags=["Child"])
def change_monthly_limit(
    parent_id: int,
    child_upi_id: str,
    new_limit: Decimal):
    if new_limit < 0:
        raise HTTPException(
            status_code=400,
            detail="Monthly limit cannot be negative"
        )
    parent_accounts = load_data("parent_db.json")
    child_accounts = load_data("child_db.json")

    if not parent_accounts or not child_accounts:
        raise HTTPException(
            status_code=404,
            detail="Account not found"
        )
    parent = None
    for account in parent_accounts:
        if account["parent_id"] == parent_id:
            parent = account
            break

    if parent is None:
        raise HTTPException(
            status_code=404,
            detail="Parent account not found"
        )
    child = None
    for account in child_accounts:
        if (
            account["upi_id"] == child_upi_id
            and account["parent_id"] == parent_id
        ):
            child = account
            break

    if child is None:
        raise HTTPException(
            status_code=404,
            detail="Child account not found"
        )
    child["monthly_allowance"] = str(new_limit)

    save_data("child_db.json", child_accounts)

    return {
        "message": "Monthly limit updated successfully",
        "child": child["name"],
        "new_monthly_limit": child["monthly_allowance"]
    }
@app.post("/bank/whitelist/{account_number}", tags=["Bank"])
def bank_whitelist(account_number: str, x_role: str | None = Header(default=None)):
    check_role(x_role, ["bank"])
    parents = load_data(PARENT_DB)
    for p in parents:
        if p["account_number"] == account_number:
            parent_id = p["parent_id"]
    acc = find_parent(parents,parent_id)
    if acc["is_active"]:
        return {"message": "Account already active"}
    acc["is_active"] = True
    acc["blocked_by"] = None
    save_data(PARENT_DB, parents)
    return {"message": "Account whitelisted"}

@app.post("/parent/whitelist/{child_account_number}", tags=["Parents"])
def parent_whitelist(child_account_number: str,
                     x_role: str | None = Header(default=None),
                     x_parent_id: str | None = Header(default=None)):
    check_role(x_role, ["parent"])
    children = load_data("child_db.json")
    child = children.get(child_account_number)
    if not child or str(child["parent_id"]) != x_parent_id:
        raise HTTPException(status_code=404, detail="Child account not found")
    if child["is_active"]:
        return {"message": "Child account already active"}
    if ["child.blocked_by"] == "bank":
        raise HTTPException(status_code=403, detail="Blocked by bank; contact the bank")
    child["is_active"] = True
    child["blocked_by"] = None
    save_data(CHILD_DB, children)
    return {"message": "Child account whitelisted"}

@app.post("/bank/block/{account_number}", tags=["Bank"])
def bank_block(account_number: str, x_role: str | None = Header(default=None)):
    allowed = ["bank"]
    check_role(x_role, allowed)
    parents = load_data(PARENT_DB)
    for p in parents:
        if p["account_number"] == account_number:
            parent_id = p["parent_id"]
    acc = find_parent(parents,parent_id)
    acc["is_active"] = False
    acc["blocked_by"] = "bank"
    save_data(PARENT_DB, parents)
    return {"message": "Account blocked"}

@app.post("/parent/block/{child_account_number}", tags=["Parents"])
def parent_block(child_upi_number: str,
                 x_parent_id: int,
                 x_role: str | None = Header(default=None)):
    allowed = ["parent"]
    check_role(x_role, allowed)
    children = load_data("child_db.json")
    for account in children:
        if account["upi_id"] == child_upi_number:
            child = account
    if not child or str(child["parent_id"]) != x_parent_id:
        raise HTTPException(status_code=404, detail="Child account not found")
    child["is_active"] = False
    child["blocked_by"] = "parent"
    save_data(CHILD_DB, children)
    return {"message": "Child account blocked"}
