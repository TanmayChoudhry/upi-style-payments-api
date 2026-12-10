import sys
import requests

BASE = "http://127.0.0.1:8000"          # where your server is running
passed = 0
failed = 0


def check(name, response, expected_status, test=None):
    """PASS if the status code is the expected one and, when a test is given,
    the test says True for the reply body (the reply, turned into Python data)."""
    global passed, failed
    ok = response.status_code == expected_status
    if ok and test is not None:
        try:
            ok = test(response.json())
        except Exception:                # the reply had a different shape than expected
            ok = False
    if ok:
        passed = passed + 1
        print("PASS  " + name)
    else:
        failed = failed + 1
        print("FAIL  " + name + "  (got " + str(response.status_code) +
              ", expected " + str(expected_status) + ")  " + response.text[:100])


# ---- test data (every expected value below was worked out by hand) ----
BANK = {"X-Role": "bank"}               # one headers dictionary for each role
PARENT = {"X-Role": "parent"}
CUSTOMER = {"X-Role": "customer"}       # a role the API does not know

P1 = "100000000001"                     # parent 1: Asha, pin 1234, starts with 5000
P2 = "100000000002"                     # parent 2: Bharat, pin 4321, starts with 100
RAVI = "8000000001@upi"                 # child of parent 1, pin 1111
SITA = "8000000002@upi"                 # child of parent 1, pin 2222
TARA = "8000000003@upi"                 # child of parent 2, pin 3333
TARA_NEW = "8000000099@upi"             # Tara's upi id after her phone number changes


def money(value, amount):
    """True when a money value (the server may send 500, "500" or "500.00") equals amount."""
    return float(value) == amount


# =====================================================================
# 1. Parents: create
# =====================================================================
check("add parent Asha",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Asha", "parent_email": "asha@mail.com", "parent_phone_number": "9000000001",
          "parent_account_number": P1, "parent_pin": 1234, "balance_amt": 5000}), 201)
check("add parent Bharat (balance 100)",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Bharat", "parent_email": "bharat@mail.com", "parent_phone_number": "9000000002",
          "parent_account_number": P2, "parent_pin": 4321, "balance_amt": 100}), 201)
check("add parent with the same account number",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Copy", "parent_email": "c@mail.com", "parent_phone_number": "9000000005",
          "parent_account_number": P1, "parent_pin": 1234, "balance_amt": 10}), 409)
check("add parent with a phone number already registered",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Copy", "parent_email": "c@mail.com", "parent_phone_number": "9000000001",
          "parent_account_number": "100000000009", "parent_pin": 1234, "balance_amt": 10}), 409)
check("add parent with a negative balance",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Neg", "parent_email": "n@mail.com", "parent_phone_number": "9000000006",
          "parent_account_number": "100000000008", "parent_pin": 1234, "balance_amt": -5}), 400)
check("add parent with a missing field (no pin)",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "NoPin", "parent_email": "n@mail.com", "parent_phone_number": "9000000007",
          "parent_account_number": "100000000007", "balance_amt": 5}), 422)
check("add parent with a 3-digit phone number",
      requests.post(BASE + "/add_parent", params={
          "parent_name": "Bad", "parent_email": "b@mail.com", "parent_phone_number": "123",
          "parent_account_number": "100000000006", "parent_pin": 1234, "balance_amt": 5}), 422)

# =====================================================================
# 2. Children: create (parent 1: 5000 -> 4500 -> 4200, parent 2: 100 -> 50)
# =====================================================================
check("add child Ravi with 500 (parent 1 left with 4500)",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 1234, "child_name": "Ravi",
          "child_phone_number": "8000000001", "child_email": "ravi@mail.com",
          "balance_amt": 500, "child_pin": 1111}), 201)
check("add child Sita with 300 (parent 1 left with 4200)",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 1234, "child_name": "Sita",
          "child_phone_number": "8000000002", "child_email": "sita@mail.com",
          "balance_amt": 300, "child_pin": 2222}), 201)
check("add child Tara under parent 2 with 50 (parent 2 left with 50)",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P2, "parent_pin": 4321, "child_name": "Tara",
          "child_phone_number": "8000000003", "child_email": "tara@mail.com",
          "balance_amt": 50, "child_pin": 3333}), 201)
check("add child with the wrong parent pin",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 9999, "child_name": "X",
          "child_phone_number": "8000000010", "child_email": "x@mail.com",
          "balance_amt": 10, "child_pin": 1111}), 403)
check("add child under a parent account that does not exist",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": "999999999999", "parent_pin": 1234, "child_name": "X",
          "child_phone_number": "8000000010", "child_email": "x@mail.com",
          "balance_amt": 10, "child_pin": 1111}), 404)
check("add child with more money than the parent has (parent 2 has 50)",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P2, "parent_pin": 4321, "child_name": "X",
          "child_phone_number": "8000000010", "child_email": "x@mail.com",
          "balance_amt": 51, "child_pin": 1111}), 400)
check("add child with a phone number already registered",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 1234, "child_name": "X",
          "child_phone_number": "8000000001", "child_email": "x@mail.com",
          "balance_amt": 10, "child_pin": 1111}), 409)
check("add child with a missing field (no child name)",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 1234,
          "child_phone_number": "8000000011", "child_email": "x@mail.com",
          "balance_amt": 10, "child_pin": 1111}), 422)

# =====================================================================
# 3. Reading a child account and balance
# =====================================================================
check("child account: Ravi's details",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: d["name"] == "Ravi" and d["parent_id"] == 1 and d["phone_number"] == "8000000001"
      and money(d["balance"], 500) and money(d["monthly_allowance"], 500)
      and money(d["monthly_spent"], 0) and d["is_active"] is True)
check("child account with the wrong pin",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI, "pin": 9999}), 403)
check("child account that does not exist",
      requests.get(BASE + "/child/account", params={"upi_id": "0000000000@upi", "pin": 1111}), 404)
check("child account without a pin",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI}), 422)
check("child balance: Ravi has 500",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: d["name"] == "Ravi" and d["upi_id"] == RAVI and money(d["balance"], 500))
check("child balance with the wrong pin",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 9999}), 403)
check("child balance of a child that does not exist",
      requests.get(BASE + "/child/balance", params={"upi_id": "0000000000@upi", "pin": 1111}), 404)

# =====================================================================
# 4. Monthly allowance (Ravi: 500 -> 600)
# =====================================================================
check("set Ravi's monthly allowance to 600",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 1234, "child_upi_id": RAVI, "new_allowance": 600}), 200,
      lambda d: d["child"] == "Ravi" and money(d["new_monthly_allowance"], 600))
check("the allowance change is saved: Ravi's allowance is 600, balance still 500",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["monthly_allowance"], 600) and money(d["balance"], 500))
check("allowance with a negative value",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 1234, "child_upi_id": RAVI, "new_allowance": -1}), 400)
check("allowance with the wrong parent pin",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 9999, "child_upi_id": RAVI, "new_allowance": 700}), 403)
check("allowance for a child that does not exist",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 1234, "child_upi_id": "0000000000@upi", "new_allowance": 700}), 404)
check("the refused allowance changes changed nothing: Ravi's allowance is still 600",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["monthly_allowance"], 600))

# =====================================================================
# 5. Transactions (Ravi 500, Sita 300)
# =====================================================================
check("Ravi pays Sita 100",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 100, "sender_pin": 1111}), 201,
      lambda d: d["message"] == "Transaction successful" and d["transaction_id"] == "000001")
check("after the payment Ravi has 400",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["balance"], 400))
check("after the payment Sita has 400",
      requests.get(BASE + "/child/balance", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: money(d["balance"], 400))
check("after the payment Ravi's monthly_spent is 100",
      requests.get(BASE + "/child/account", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["monthly_spent"], 100))
check("payment with the wrong sender pin",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 10, "sender_pin": 9999}), 403)
check("payment to a receiver that does not exist",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": "0000000000@upi", "amount": 10, "sender_pin": 1111}), 404)
check("payment of 0",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 0, "sender_pin": 1111}), 400)
check("payment to yourself",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": RAVI, "amount": 10, "sender_pin": 1111}), 400)
check("payment of more than the balance (Ravi has 400)",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 1000, "sender_pin": 1111}), 400)
check("payment without an amount",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "sender_pin": 1111}), 422)
check("the refused payments changed nothing: Ravi still has 400",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["balance"], 400))
check("the refused payments changed nothing: Sita still has 400",
      requests.get(BASE + "/child/balance", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: money(d["balance"], 400))

# =====================================================================
# 6. Transaction history (only the one payment so far)
# =====================================================================
check("Ravi's history: one DEBIT of 100 to Sita",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: len(d) == 1 and d[0]["direction"] == "DEBIT" and d[0]["other_party"] == "Sita"
      and money(d[0]["amount"], 100) and d[0]["status"] == "Success" and d[0]["type"] == "PAYMENT")
check("Sita's history: one CREDIT of 100 from Ravi",
      requests.get(BASE + "/transactions/history", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: len(d) == 1 and d[0]["direction"] == "CREDIT" and d[0]["other_party"] == "Ravi"
      and money(d[0]["amount"], 100))
check("Tara's history is empty",
      requests.get(BASE + "/transactions/history", params={"upi_id": TARA, "pin": 3333}), 200,
      lambda d: d == [])
check("history filtered by status Success: 1 record",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 1111, "status": "Success"}), 200,
      lambda d: len(d) == 1)
check("history filtered by status Failed: empty (refused payments are not saved)",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 1111, "status": "Failed"}), 200,
      lambda d: d == [])
check("history with a status that does not exist",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 1111, "status": "Maybe"}), 422)
check("history with the wrong pin",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 9999}), 403)
check("history of a child that does not exist",
      requests.get(BASE + "/transactions/history", params={"upi_id": "0000000000@upi", "pin": 1111}), 404)

# =====================================================================
# 7. Pocket money (all children were created this month, so nothing new is credited)
# =====================================================================
check("pocket money as bank: already credited this month",
      requests.post(BASE + "/pocket-money", params={"child_upi_id": RAVI}, headers=BANK), 200,
      lambda d: d == "Pocket money already credited for this month")
check("pocket money did not change Ravi's balance: still 400",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["balance"], 400))
check("pocket money as parent (wrong role)",
      requests.post(BASE + "/pocket-money", params={"child_upi_id": RAVI}, headers=PARENT), 403)
check("pocket money as an unknown role",
      requests.post(BASE + "/pocket-money", params={"child_upi_id": RAVI}, headers=CUSTOMER), 403)
check("pocket money without the X-Role header",
      requests.post(BASE + "/pocket-money", params={"child_upi_id": RAVI}), 422)
check("pocket money for a child that does not exist",
      requests.post(BASE + "/pocket-money", params={"child_upi_id": "0000000000@upi"}, headers=BANK), 404)

# =====================================================================
# 8. Update accounts (204 means "done, nothing to send back")
# =====================================================================
check("update parent Asha's name",
      requests.put(BASE + "/update_parent", params={
          "parent_account_number": P1, "pin": 1234, "new_name": "Asha Rao"}), 204)
check("update parent with the wrong pin",
      requests.put(BASE + "/update_parent", params={
          "parent_account_number": P1, "pin": 9999, "new_name": "Hacker"}), 403)
check("update a parent that does not exist",
      requests.put(BASE + "/update_parent", params={
          "parent_account_number": "999999999999", "pin": 1234, "new_name": "Nobody"}), 404)
check("update parent with a phone number that is not 10 digits",
      requests.put(BASE + "/update_parent", params={
          "parent_account_number": P1, "pin": 1234, "new_phone": "12345"}), 400)
check("update parent with a phone number already registered (Bharat's)",
      requests.put(BASE + "/update_parent", params={
          "parent_account_number": P1, "pin": 1234, "new_phone": "9000000002"}), 409)
check("update Sita's name to Sita K",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P1, "child_upi_id": SITA, "child_pin": 2222,
          "child_new_name": "Sita K"}), 204)
check("the new name is saved: Sita's name is Sita K",
      requests.get(BASE + "/child/account", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: d["name"] == "Sita K")
check("update a child with the wrong child pin",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P1, "child_upi_id": SITA, "child_pin": 9999,
          "child_new_name": "Hacker"}), 403)
check("update a child of a parent that does not exist",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": "999999999999", "child_upi_id": SITA, "child_pin": 2222,
          "child_new_name": "Nobody"}), 404)
check("update a child that does not exist",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P1, "child_upi_id": "0000000000@upi", "child_pin": 2222,
          "child_new_name": "Nobody"}), 404)
check("update a child with a phone number that is not 10 digits",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P1, "child_upi_id": SITA, "child_pin": 2222,
          "child_new_phone_number": "12345"}), 400)
check("update a child with a phone number already registered (Ravi's)",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P1, "child_upi_id": SITA, "child_pin": 2222,
          "child_new_phone_number": "8000000001"}), 409)
check("the refused updates changed nothing: Sita's name is still Sita K",
      requests.get(BASE + "/child/account", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: d["name"] == "Sita K" and d["phone_number"] == "8000000002")
check("change Tara's phone number to 8000000099",
      requests.put(BASE + "/update_children", params={
          "parent_account_number": P2, "child_upi_id": TARA, "child_pin": 3333,
          "child_new_phone_number": "8000000099"}), 204)
check("Tara's old upi id no longer exists",
      requests.get(BASE + "/child/balance", params={"upi_id": TARA, "pin": 3333}), 404)
check("Tara's new upi id works and her balance is still 50",
      requests.get(BASE + "/child/balance", params={"upi_id": TARA_NEW, "pin": 3333}), 200,
      lambda d: d["upi_id"] == TARA_NEW and money(d["balance"], 50))

# =====================================================================
# 9. Block and whitelist: children (Sita is blocked by her parent)
# =====================================================================
check("parent blocks Sita",
      requests.post(BASE + "/parent/block/" + SITA, params={"x_parent_pin": 1234}, headers=PARENT), 200,
      lambda d: d == {"message": "Child account blocked"})
check("Sita is now inactive",
      requests.get(BASE + "/child/account", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: d["is_active"] is False)
check("Ravi cannot pay a blocked child",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 10, "sender_pin": 1111}), 403)
check("a blocked child cannot pay",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": SITA, "receiver_upi_id": RAVI, "amount": 10, "sender_pin": 2222}), 403)
check("block a child as bank (wrong role)",
      requests.post(BASE + "/parent/block/" + RAVI, params={"x_parent_pin": 1234}, headers=BANK), 403)
check("block a child with the wrong parent pin",
      requests.post(BASE + "/parent/block/" + RAVI, params={"x_parent_pin": 9999}, headers=PARENT), 403)
check("block a child that does not exist",
      requests.post(BASE + "/parent/block/0000000000@upi", params={"x_parent_pin": 1234}, headers=PARENT), 404)
check("block a child without the X-Role header",
      requests.post(BASE + "/parent/block/" + RAVI, params={"x_parent_pin": 1234}), 422)
check("whitelist Sita as the wrong role",
      requests.post(BASE + "/parent/whitelist/" + SITA, params={"x_parent_pin": 1234}, headers=BANK), 403)
check("whitelist Sita with the wrong parent pin",
      requests.post(BASE + "/parent/whitelist/" + SITA, params={"x_parent_pin": 9999}, headers=PARENT), 403)
check("whitelist a child that does not exist",
      requests.post(BASE + "/parent/whitelist/0000000000@upi", params={"x_parent_pin": 1234}, headers=PARENT), 404)
check("parent whitelists Sita",
      requests.post(BASE + "/parent/whitelist/" + SITA, params={"x_parent_pin": 1234}, headers=PARENT), 200,
      lambda d: d == {"message": "Child account whitelisted"})
check("whitelist Sita again: already active",
      requests.post(BASE + "/parent/whitelist/" + SITA, params={"x_parent_pin": 1234}, headers=PARENT), 200,
      lambda d: d == {"message": "Child account already active"})
check("after whitelisting, Ravi pays Sita 50 (Ravi 350, Sita 450)",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 50, "sender_pin": 1111}), 201,
      lambda d: d["transaction_id"] == "000002")
check("Ravi has 350 and Sita has 450",
      requests.get(BASE + "/child/balance", params={"upi_id": SITA, "pin": 2222}), 200,
      lambda d: money(d["balance"], 450))
check("Ravi's history now has 2 records, newest last",
      requests.get(BASE + "/transactions/history", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: len(d) == 2 and money(d[0]["amount"], 100) and money(d[1]["amount"], 50))

# =====================================================================
# 10. Block and whitelist: parents, done by the bank (Asha, parent 1)
# =====================================================================
check("bank blocks Asha",
      requests.post(BASE + "/bank/block/" + P1, params={"employee_id": "B001", "password": "pwd"}, headers=BANK), 200,
      lambda d: d == {"message": "Account blocked"})
check("a blocked parent cannot add a child",
      requests.post(BASE + "/add_child", params={
          "parent_account_number": P1, "parent_pin": 1234, "child_name": "Late",
          "child_phone_number": "8000000050", "child_email": "l@mail.com",
          "balance_amt": 10, "child_pin": 1111}), 403)
check("a child of a blocked parent cannot pay",
      requests.post(BASE + "/transaction", params={
          "sender_upi_id": RAVI, "receiver_upi_id": SITA, "amount": 10, "sender_pin": 1111}), 403)
check("a blocked parent cannot change the allowance",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 1234, "child_upi_id": RAVI, "new_allowance": 700}), 403)
check("the refused payment changed nothing: Ravi still has 350",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["balance"], 350))
check("block a parent with the wrong role",
      requests.post(BASE + "/bank/block/" + P2, params={"employee_id": "B001", "password": "pwd"}, headers=PARENT), 403)
check("block a parent with the wrong employee password",
      requests.post(BASE + "/bank/block/" + P2, params={"employee_id": "B001", "password": "wrong"}, headers=BANK), 403)
check("block a parent with an employee id that does not exist",
      requests.post(BASE + "/bank/block/" + P2, params={"employee_id": "B999", "password": "pwd"}, headers=BANK), 404)
check("block a parent account that does not exist",
      requests.post(BASE + "/bank/block/999999999999", params={"employee_id": "B001", "password": "pwd"}, headers=BANK), 404)
check("whitelist a parent with the wrong role",
      requests.post(BASE + "/bank/whitelist/" + P1, params={"employee_id": "B001", "password": "pwd"}, headers=CUSTOMER), 403)
check("whitelist a parent with the wrong employee password",
      requests.post(BASE + "/bank/whitelist/" + P1, params={"employee_id": "B001", "password": "wrong"}, headers=BANK), 403)
check("whitelist a parent account that does not exist",
      requests.post(BASE + "/bank/whitelist/999999999999", params={"employee_id": "B001", "password": "pwd"}, headers=BANK), 404)
check("bank whitelists Asha",
      requests.post(BASE + "/bank/whitelist/" + P1, params={"employee_id": "B002", "password": "pwd"}, headers=BANK), 200,
      lambda d: d == {"message": "Account whitelisted"})
check("whitelist Asha again: already active",
      requests.post(BASE + "/bank/whitelist/" + P1, params={"employee_id": "B002", "password": "pwd"}, headers=BANK), 200,
      lambda d: d == {"message": "Account already active"})
check("after whitelisting, the allowance can be changed to 700",
      requests.put(BASE + "/child/monthly-allowance",
                   params={"parent_pin": 1234, "child_upi_id": RAVI, "new_allowance": 700}), 200,
      lambda d: money(d["new_monthly_allowance"], 700))

# =====================================================================
# 11. Delete accounts (204)
# =====================================================================
check("delete a child with the wrong pin",
      requests.delete(BASE + "/delete/child_account", params={
          "parent_account_number": P2, "pin": 9999, "upi_id": TARA_NEW}), 403)
check("delete a child that does not exist",
      requests.delete(BASE + "/delete/child_account", params={
          "parent_account_number": P2, "pin": 3333, "upi_id": "0000000000@upi"}), 404)
check("delete Tara",
      requests.delete(BASE + "/delete/child_account", params={
          "parent_account_number": P2, "pin": 3333, "upi_id": TARA_NEW}), 204)
check("Tara is gone",
      requests.get(BASE + "/child/balance", params={"upi_id": TARA_NEW, "pin": 3333}), 404)
check("delete a parent with the wrong pin",
      requests.delete(BASE + "/delete/parent_account", params={"parent_account_number": P2, "pin": 9999}), 403)
check("delete a parent that does not exist",
      requests.delete(BASE + "/delete/parent_account", params={"parent_account_number": "999999999999", "pin": 4321}), 404)
check("delete parent Bharat",
      requests.delete(BASE + "/delete/parent_account", params={"parent_account_number": P2, "pin": 4321}), 204)
check("Asha's children are not touched: Ravi still has 350",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 200,
      lambda d: money(d["balance"], 350))
check("delete parent Asha (her children go too)",
      requests.delete(BASE + "/delete/parent_account", params={"parent_account_number": P1, "pin": 1234}), 204)
check("Ravi is gone after his parent was deleted",
      requests.get(BASE + "/child/balance", params={"upi_id": RAVI, "pin": 1111}), 404)
check("Sita is gone after her parent was deleted",
      requests.get(BASE + "/child/balance", params={"upi_id": SITA, "pin": 2222}), 404)

print("\nPassed: " + str(passed) + "   Failed: " + str(failed))
sys.exit(1 if failed > 0 else 0)
