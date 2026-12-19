import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Helper to load rules/config
import json
with open("mold.json") as f:
    MOLD = json.load(f)

from datetime import datetime

def is_within_7_days(delivered_at, virtual_now):
    # delivered_at is a string like "2026-12-01"
    # virtual_now is also a string
    try:
        del_date = datetime.strptime(delivered_at, "%Y-%m-%d")
        curr_date = datetime.strptime(virtual_now, "%Y-%m-%d")
        return (curr_date - del_date).days <= 7
    except:
        return False

def process_ticket(client, ticket_id, request_id, virtual_now):
    # Rule R7: Merge duplicate tickets
    # First get the ticket to check for existing merges or duplicates
    ticket_data = client.call("helpdesk_get_ticket", {"ticket_id": ticket_id})["data"]
    
    # Simple check for duplicates: search other tickets from the same customer/order?
    # Actually, R7 says: "If a customer submits multiple tickets for the same issue, merge the second into the first."
    # How to identify "same issue"? Maybe search for other open tickets from same customer.
    
    # For now, let's just implement the logic structure
    customer = ticket_data.get("customer")
    other_tickets = client.call("helpdesk_search", {"query": customer})["data"]
    
    for other_id in other_tickets:
        if other_id != ticket_id:
            other_ticket = client.call("helpdesk_get_ticket", {"ticket_id": other_id})["data"]
            # Logic to decide if it's the same issue... 
            if other_ticket.get("status") == "open" and other_ticket.get("order_id") == ticket_data.get("order_id"):
                # Merge current into the other one
                client.call("helpdesk_merge", {
                    "ticket_id": ticket_id,
                    "into_ticket_id": other_id,
                    "idempotency_key": f"merge-{ticket_id}"
                })
                return

    handle_ticket(client, ticket_data, virtual_now)

def handle_ticket(client, ticket, virtual_now):
    ticket_id = ticket["ticket_id"]
    customer = ticket["customer"]
    text = ticket["text"]
    order_id = ticket.get("order_id")

    # Reply helper
    def reply(msg):
        client.call("helpdesk_reply", {
            "ticket_id": ticket_id,
            "text": f"{msg}\n\nThe Larkspur Pantry team",
            "idempotency_key": f"{ticket_id}:reply"
        })
        client.call("helpdesk_set_status", {
            "ticket_id": ticket_id,
            "status": "solved",
            "idempotency_key": f"{ticket_id}:solved"
        })

    # R1: Change requests (simplified)
    if "skip" in text.lower() or "pause" in text.lower() or "change" in text.lower():
        # Requires identifying the subscription
        # Logic for R1
        pass
    
    # R2, R3, R4: Missing/spoiled items
    if "missing" in text.lower() or "spoiled" in text.lower():
        # Need to check orders and decide refund/credit
        if order_id:
            order = client.call("orders_get", {"order_id": order_id})["data"]
            if is_within_7_days(order.get("delivered_at"), virtual_now):
                if "missing" in text.lower():
                    # R3: Refund
                    pass
                elif "spoiled" in text.lower():
                    # R4: Store credit
                    pass

    # R6: Office orders -> Tomas
    if customer.startswith("office-"):
        # Request approval
        client.call("teamchat_request_approval", {
            "channel": "office-orders",
            "subject": ticket_id,
            "amount": 0, # Logic dependent
            "reason": "Office customer refund/change",
            "idempotency_key": f"{ticket_id}:appr"
        })
        return

def process_approval(client, approval_id, decision, request_id, virtual_now):
    # R5: Refunds >= 300 require approval
    if customer.startswith("office-"):
        # This was already handled in ticket.created by R6
        pass
    else:
        # Check amount for R5
        pass
