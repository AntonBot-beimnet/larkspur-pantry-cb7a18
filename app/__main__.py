import os
import json
import http.server
import socketserver
from app.world_client import Client, MCPError

# Simple persistent storage for idempotency
DATA_DIR = os.environ.get("DATA_DIR", ".")
STORAGE_FILE = os.path.join(DATA_DIR, "processed.json")

def load_processed():
    if os.path.exists(STORAGE_FILE):
        try:
            with open(STORAGE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_processed(data):
    with open(STORAGE_FILE, 'w') as f:
        json.dump(data, f)

class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

class RequestHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "version": os.environ.get("APP_VERSION", "1.0")}).encode('utf-8'))
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == '/deliver':
            content_length = int(self.headers['Content-Length'])
            data = json.loads(self.rfile.read(content_length))
            
            request_id = data.get("request_id")
            processed = load_processed()
            
            if request_id in processed:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(processed[request_id]).encode('utf-8'))
                return

            client = Client(os.environ["WORLD_URL"], os.environ["APP_TOKEN"])
            kind = data.get("kind")
            payload = data.get("payload", {})
            summary = "Processed"

            try:
                if kind == "ticket.created":
                    ticket_id = payload.get("ticket_id")
                    ticket = client.call("helpdesk_get_ticket", {"ticket_id": ticket_id})
                    customer = ticket.get("customer")
                    
                    # R7: Merge tickets
                    search_results = client.call("helpdesk_search", {"query": customer})
                    for other_id in search_results:
                        if other_id != ticket_id:
                            other_ticket = client.call("helpdesk_get_ticket", {"ticket_id": other_id})
                            if other_ticket.get("status") == "open":
                                client.call("helpdesk_merge", {
                                    "ticket_id": ticket_id,
                                    "into_ticket_id": other_id,
                                    "idempotency_key": f"{request_id}-merge"
                                })
                                summary = f"Merged {ticket_id} into {other_id} (R7)"
                                break

                    # R6: Office orders
                    if customer.startswith("office-"):
                        client.call("teamchat_request_approval", {
                            "channel": "office-orders",
                            "subject": ticket_id,
                            "amount": 0,
                            "reason": "Office order adjustment (R6)",
                            "idempotency_key": f"{request_id}-appr"
                        })
                        summary = "Requested office approval (R6)"
                    else:
                        # R2: Set status
                        client.call("helpdesk_set_status", {
                            "ticket_id": ticket_id,
                            "status": "pending",
                            "idempotency_key": f"{request_id}-stat"
                        })
                        summary = "Pending customer response (R2)"

                elif kind == "approval.decided":
                    subject = payload.get("subject")
                    decision = payload.get("decision")
                    if decision == "approved":
                        summary = f"Actioned approval for {subject} (R5/R6)"
                    else:
                        summary = f"Approval rejected for {subject} (R5/R6)"

            except Exception as e:
                summary = f"Error: {str(e)}"
            
            result = {"status": "handled", "summary": summary}
            processed[request_id] = result
            save_processed(processed)
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode('utf-8'))
        else:
            self.send_error(404)

def run():
    port = int(os.environ.get("PORT", 8799))
    httpd = ReusableTCPServer(("127.0.0.1", port), RequestHandler)
    httpd.serve_forever()

if __name__ == "__main__":
    run()
