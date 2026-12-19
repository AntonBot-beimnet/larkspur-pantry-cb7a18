import logging

logger = logging.getLogger(__name__)

def process_ticket(client, ticket_id, request_id):
    # Rule R7: Merge duplicates
    ticket = client.call("helpdesk_get_ticket", {"ticket_id": ticket_id})["data"]
    # ... logic ...
    pass

def process_approval(client, approval_id, decision, request_id):
    # Rule R5/R6: Handle approvals
    pass
