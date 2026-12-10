import json
import os
from decimal import Decimal
from datetime import datetime
from typing import Literal
from fastapi import FastAPI, Header, HTTPException, status, Response
from pydantic import BaseModel, Field, model_validator

app = FastAPI(
    title="UPI Payment API",
    description="A simulated UPI system for parent and child accounts, allowances, payments and transaction management.",
    version="1.0"
)

# region Class Models
class parent_account(BaseModel):
    name: str = Field(description="Parent's Full Name")
    email: str = Field(description="Parent's Registered Email Address")
    phone_number: str = Field(description="Parent's Phone Number", min_length=10, max_length=10, pattern=r"^\d{10}$")
    account_number: str = Field(description="Unique Parent Account Number", min_length=12, max_length=14)
    upi_id: str = ""
    parent_id: int
    is_active: bool = True
    pin: int = Field(description="4-digit PIN for the parent account", ge=1000, le=9999)
    created_at: datetime = Field(default_factory=datetime.now)
    balance: Decimal = Field(default=Decimal("0.00"), ge=0)
    @model_validator(mode="after")
    def generate_upi_id(self):
        self.upi_id = f"{self.phone_number}@upi"
        return self

class child_account(BaseModel):
    child_id: int
    parent_id: int
    name: str = Field(description="Child's Full Name")
    email: str = Field(description="Child's Registered Email Address")
    phone_number: str = Field(description="Child's Phone Number", min_length=10, max_length=10, pattern=r"^\d{10}$")
    upi_id: str 
    balance: Decimal = Field(default=Decimal("0.00"), ge=0)
    monthly_allowance: Decimal = Field(
        default=Decimal("0.00"),
        description="Monthly Allowance Set By Parent",
        ge=0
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
    name: str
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
# endregion

# region Files
PARENT_DB = "parent_db.json"
CHILD_DB = "child_db.json"
BANK_DB = "bank_db.json"

starter_employees = [
    bank(id=1, employee_id="B001", password="pwd", name="Ayansh", email="email"),
    bank(id=2, employee_id="B002", password="pwd", name="Himanchal", email="email"),
    bank(id=3, employee_id="B003", password="pwd", name="Rahul", email="email"),
    bank(id=4, employee_id="B004", password="pwd", name="Shlok", email="email"),
    bank(id=5, employee_id="B005", password="pwd", name="Tanmay", email="email"),
    bank(id=6, employee_id="B006", password="pwd", name="Vatsal", email="email"),
]
starter_data = [employee.model_dump(mode="json") for employee in starter_employees]
if not os.path.exists(BANK_DB):
    with open(BANK_DB,"w",encoding="utf-8") as file:
        json.dump(starter_data, file, indent=3, ensure_ascii=False)
# endregion

# region Helper Functions
def reset_monthly(child):
    current_month = datetime.now().strftime("%Y-%m")
    parents = load_data(PARENT_DB)
    child_data = load_data(CHILD_DB)
    for account in parents:
        if account["parent_id"] == child["parent_id"]:
            parent = account
            break
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")
    if not parent["is_active"]:
        raise HTTPException(status_code=403,detail="Parent account is inactive")
    if (child["allowance_month"] != current_month):
        child["monthly_spent"] = "0.00"
        if (Decimal(child["monthly_allowance"]) > Decimal(parent["balance"])):
            raise HTTPException(status_code=400, detail="Parent's balance is insufficient to provide the monthly allowance.")
        child["balance"] = str(Decimal(child["balance"]) + Decimal(child["monthly_allowance"]))
        parent["balance"] = str(Decimal(parent["balance"]) - Decimal(child["monthly_allowance"]))
        child["allowance_month"] = current_month
        for i, account in enumerate(child_data):
            if account["upi_id"] == child["upi_id"]:
                child_data[i] = child
                break
        else:
            raise HTTPException(status_code=404, detail="Child account not found")
        save_data(PARENT_DB, parents)
        save_data(CHILD_DB, child_data)

def save_data(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=3, ensure_ascii=False)

def load_data(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data if data else []

def find_child(children, upi_id):
    """Return the child with this UPI id, or stop with 404."""
    for child in children:
        if child["upi_id"] == upi_id:
            return child
    raise HTTPException(status_code=404, detail="Account not found")

def check_role(x_role, allowed):
    """Stop the request unless the X-Role header is one of the allowed roles."""
    if x_role not in allowed:
        raise HTTPException(status_code=403, detail="Not allowed")
#endregion
#region Endpoints

#basic endpoint to check if the API is running
@app.get("/")
def root():
    return {"message": "Welcome to the UPI Payment API! Please refer to /docs for available endpoints."}

# region Ayansh Side

#endpoint to add a parent account to the database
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
    if balance_amt < 0:
        raise HTTPException(status_code=400, detail="Balance cannot be negative")
    parent_data = load_data(PARENT_DB)
    if len(parent_phone_number) != 10 or not parent_phone_number.isdigit():
        raise HTTPException(status_code=422, detail="Invalid phone number")
    parent_data = load_data(PARENT_DB)
    # raising exceptions for various error conditions

    if any(p["account_number"] == parent_account_number for p in parent_data):
        raise HTTPException(status_code=409,detail="Account number already exists")
    if any(account["phone_number"] == parent_phone_number for account in parent_data + load_data(CHILD_DB)):
        raise HTTPException(status_code=409, detail="Phone number already registered")

    #assigning a unique parent_id to the new parent account and saving it to the database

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

#endpoint to update parent account details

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
        if existing["account_number"] == parent_account_number:
            if existing["pin"] == pin:
                if new_name is not None:
                    existing["name"] = new_name
                if new_email is not None:
                    existing["email"] = new_email
                if new_phone is not None and (existing["phone_number"] != new_phone):
                    if len(new_phone) != 10 or not new_phone.isdigit():
                        raise HTTPException(status_code=400, detail="Invalid phone number")
                    if any(account["phone_number"] == new_phone for account in parent_data + load_data(CHILD_DB)):
                        raise HTTPException(status_code=409, detail="Phone number already registered")
                    existing["phone_number"] = new_phone
                    existing["upi_id"] = f"{existing['phone_number']}@upi"
                save_data(PARENT_DB, parent_data)
                return Response(status_code=status.HTTP_204_NO_CONTENT)
            raise HTTPException(status_code=403, detail="Invalid pin")
    raise HTTPException(status_code=404, detail="Parent account not found")         

#endpoint to add a child account to the database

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
    if balance_amt < 0:
        raise HTTPException(status_code=400, detail="Balance cannot be negative")
    parent_data = load_data(PARENT_DB)
    child_data = load_data(CHILD_DB)
    # raising exceptions for various error conditions

    for p in parent_data:
        if p["account_number"] == parent_account_number:
            if p["pin"] == parent_pin:
                parent = p
                break
            raise HTTPException(status_code=403, detail="Invalid pin")
    else:
        raise HTTPException(status_code=404,detail="Parent account not found")
    if not parent["is_active"]:
        raise HTTPException(status_code=403, detail="Parent account is inactive")
    if balance_amt > Decimal(parent["balance"]):
        raise HTTPException(status_code=400,detail="Insufficient balance in parent's account")
    if any(account["phone_number"] == child_phone_number for account in parent_data + child_data):
        raise HTTPException(status_code=409, detail="Phone number already registered")
    c_id = max([p["child_id"] for p in child_data], default = 0)+1 if child_data else 1
    #adding the new child account to the database and updating the parent's balance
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

#endpoint to update child account details

@app.put("/update_children", 
         summary="Update account details", 
         tags=["Child"], 
         status_code=status.HTTP_204_NO_CONTENT)
def update_child_account_details(
    parent_account_number: str, 
    child_upi_id: str,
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
        if existing["parent_id"] == parent["parent_id"] and existing["upi_id"] == child_upi_id:
            if existing["pin"] == child_pin:
                if child_new_name is not None:
                    existing["name"] = child_new_name
                if child_new_email is not None:
                    existing["email"] = child_new_email
                if child_new_phone_number is not None and (existing["phone_number"] != child_new_phone_number):
                    if len(child_new_phone_number) != 10 or not child_new_phone_number.isdigit():
                        raise HTTPException(status_code=400, detail="Invalid phone number")
                    if any(account["phone_number"] == child_new_phone_number for account in parent_data + child_data):
                        raise HTTPException(status_code=409, detail="Phone number already registered")
                    existing["phone_number"] = child_new_phone_number
                    existing["upi_id"] = f"{existing['phone_number']}@upi"
                save_data(CHILD_DB, child_data)
                return Response(status_code=status.HTTP_204_NO_CONTENT)
            raise HTTPException(status_code=403, detail="Invalid pin")
    raise HTTPException(status_code=404, detail="Child account not found")
# endregion

# region Vatsal Side 

#endpoint to make transactions between child accounts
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
    # Raising exceptions for various error conditions
    if not sender_account or not receiver_account:
        raise HTTPException(status_code=404, detail="Sender or Receiver account not found")
    if sender_account["pin"] != sender_pin:
        raise HTTPException(status_code=403, detail="Invalid PIN for sender's account") 
    if sender_account == receiver_account:
        raise HTTPException(status_code=400, detail="Sender and receiver cannot be the same account")
    if not sender_account["is_active"] or not receiver_account["is_active"]:
        raise HTTPException(status_code=403, detail="Sender or Receiver account is inactive")
    for account in load_data(PARENT_DB):
        if account["parent_id"] == sender_account["parent_id"] or account["parent_id"] == receiver_account["parent_id"]:
            if not account["is_active"]:
                raise HTTPException(status_code=403, detail="Parent account of sender or receiver is inactive")
    reset_monthly(sender_account)
    if Decimal(sender_account["balance"]) < amount:
        raise HTTPException(status_code=400, detail="Insufficient balance in sender's account")
    # Perform the transaction
    sender_account["balance"] = str(Decimal(sender_account["balance"]) - amount)
    receiver_account["balance"] = str(Decimal(receiver_account["balance"]) + amount)
    # Update monthly spent for the sender
    sender_account["monthly_spent"] = str(Decimal(sender_account["monthly_spent"]) + amount)
    save_data(CHILD_DB, children_db)

    # Logging the transaction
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
    # Returning transaction status with a unique transaction ID
    return {"message": "Transaction successful", "transaction_id": f"{t_id:06d}"}

# Returning details of a child account based on UPI ID and PIN

@app.get("/child/account", tags=["Child"])
def account_details(upi_id: str, pin: int):
    child_accounts = load_data("child_db.json")

    #incase there are no child accounts in the database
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

# endregion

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
        raise HTTPException(status_code=403, detail="Incorrect pin")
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
        if (parent["parent_id"] == account["parent_id"] and account["upi_id"] == upi_id):
            if account["pin"] == pin:
                child_accounts.remove(account)
                break
            else:
                raise HTTPException(status_code=403, detail="Invalid pin")
    else:
        raise HTTPException(status_code=404, detail="Account not found")
    save_data(CHILD_DB, child_accounts)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
# endregion

# region Rahul Side

# view transaction history of a child account based on UPI ID and PIN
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

# crediting monthly pocket money to a child account (must be done manually once per month)
@app.post("/pocket-money", 
          summary="Credit monthly pocket money to a child account",
          tags=["Pocket Money"]
          )
def give_pocket_money(child_upi_id: str,
                      x_role: str = Header()):
    check_role(x_role, ["bank"])
    children = load_data(CHILD_DB)
    for account in children:
        if account["upi_id"] == child_upi_id:
            child = account
            break
    else:
        raise HTTPException(status_code=404, detail="Child account not found")
    if child["is_active"] == False:
        raise HTTPException(status_code=403, detail="Child account is inactive")
    for p in load_data(PARENT_DB):
        if p["parent_id"] == child["parent_id"]:
            if not p["is_active"]:
                raise HTTPException(status_code=403, detail="Parent account is inactive")
            break
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")
    this_month = datetime.now().strftime("%Y-%m")                  # for example "2026-11"
    if this_month != child["allowance_month"]:
        reset_monthly(child)
        save_data(CHILD_DB, children)
        return "Pocket money credited successfully"
    else:
        return "Pocket money already credited for this month"

# region Himanchal side

# endpoint to check the balance of a child account based on UPI ID and PIN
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

#change a child account's monthly allowance based on the parent's PIN and child's UPI ID

@app.put("/child/monthly-allowance", tags=["Child"])
def change_monthly_allowance(
    parent_pin: int,
    child_upi_id: str,
    new_allowance: Decimal):
    if new_allowance < 0:
        raise HTTPException(
            status_code=400,
            detail="Monthly allowance cannot be negative"
        )
    parent_accounts = load_data(PARENT_DB)
    child_accounts = load_data(CHILD_DB)
    if not parent_accounts or not child_accounts:
        raise HTTPException(
            status_code=404,
            detail="Account not found"
        )
    for account in child_accounts:
        if account["upi_id"] == child_upi_id:
            child = account
            break
    else:
        raise HTTPException(status_code=404, detail="Account not found")
    for account in parent_accounts:
        if account["parent_id"] == child["parent_id"]:
            if account["pin"] == parent_pin:
                if not account["is_active"]:
                    raise HTTPException(status_code=403, detail="Parent account is inactive")
                break
            else:
                raise HTTPException(status_code=403, detail="Invalid pin")
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")
    child["monthly_allowance"] = str(new_allowance)
    save_data("child_db.json", child_accounts)
    return {
        "message": "Monthly allowance updated successfully",
        "child": child["name"],
        "new_monthly_allowance": child["monthly_allowance"]
    }

# region Shlok side

# whitelist a parent account based on the bank employee's credentials and the parent's account number

@app.post("/bank/whitelist/{account_number}", tags=["Bank"])
def bank_whitelist(account_number: str, 
                   employee_id: str,
                   password: str,
                   x_role: str = Header()):
    check_role(x_role, ["bank"])
    for employee in load_data(BANK_DB):
        if employee["employee_id"] == employee_id:
            if not employee["is_active"]:
                raise HTTPException(status_code=403, detail="Employee account is inactive")
            if employee["password"] != password:
                raise HTTPException(status_code=403, detail="Invalid password")
            break
    else:
        raise HTTPException(status_code=404, detail="Bank employee not found")
    parents = load_data(PARENT_DB)
    for p in parents:
        if p["account_number"] == account_number:
            acc = p
            break
    else:
        raise HTTPException(status_code=404, detail="Account not found")
    if acc["is_active"]:
        return {"message": "Account already active"}
    acc["is_active"] = True
    acc["blocked_by"] = None
    save_data(PARENT_DB, parents)
    return {"message": "Account whitelisted"}

#whitelist a child account based on the parent's PIN and the child's UPI ID

@app.post("/parent/whitelist/{child_upi_number}", tags=["Parents"])
def parent_whitelist(child_upi_number: str,
                     x_parent_pin: int,
                     x_role: str = Header()):
    check_role(x_role, ["parent"])
    children = load_data(CHILD_DB)
    for account in children:
        if account["upi_id"] == child_upi_number:
            child = account
            break
    else:
        raise HTTPException(status_code=404, detail="Child account not found")
    for account in load_data(PARENT_DB):
        if account["parent_id"] == child["parent_id"]:
            parent = account
            if account["pin"] == x_parent_pin:
                break
            else:
                raise HTTPException(status_code=403, detail="Invalid pin")
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")
    if not parent["is_active"]:
        raise HTTPException(status_code=403, detail="Parent account is inactive")
    if child["is_active"]:
        return {"message": "Child account already active"}
    child["is_active"] = True
    child["blocked_by"] = None
    save_data(CHILD_DB, children)
    return {"message": "Child account whitelisted"}

#block a parent account based on the bank employee's credentials and the parent's account number

@app.post("/bank/block/{account_number}", tags=["Bank"])
def bank_block(account_number: str, 
               employee_id: str, 
               password: str,
               x_role: str = Header()):
    allowed = ["bank"]
    check_role(x_role, allowed)
    for employee in load_data(BANK_DB):
        if employee["employee_id"] == employee_id:
            if not employee["is_active"]:
                raise HTTPException(status_code=403, detail="Employee account is inactive")
            if employee["password"] != password:
                raise HTTPException(status_code=403, detail="Invalid password")
            break
    else:
        raise HTTPException(status_code=404, detail="Bank employee not found")
    parents = load_data(PARENT_DB)
    for p in parents:
        if p["account_number"] == account_number:
            acc = p
            break
    else:
        raise HTTPException(status_code=404, detail="Account not found")
    acc["is_active"] = False
    acc["blocked_by"] = "bank"
    save_data(PARENT_DB, parents)
    return {"message": "Account blocked"}

#block a child account based on the parent's PIN and the child's UPI ID

@app.post("/parent/block/{child_upi_number}", tags=["Parents"])
def parent_block(child_upi_number: str,
                 x_parent_pin: int,
                 x_role: str = Header()):
    allowed = ["parent"]
    check_role(x_role, allowed)
    children = load_data("child_db.json")
    for account in children:
        if account["upi_id"] == child_upi_number:
            child = account
            break
    else:
        raise HTTPException(status_code=404, detail="Child account not found")
    for account in load_data(PARENT_DB):
        if account["parent_id"] == child["parent_id"]:
            if account["pin"] == x_parent_pin:
                if not account["is_active"]:
                    raise HTTPException(status_code=403, detail="Parent account is inactive")
                break
            else:
                raise HTTPException(status_code=403, detail="Invalid pin")
    else:
        raise HTTPException(status_code=404, detail="Parent account not found")
    child["is_active"] = False
    child["blocked_by"] = "parent"
    save_data(CHILD_DB, children)
    return {"message": "Child account blocked"}
# endregion
# endregion
