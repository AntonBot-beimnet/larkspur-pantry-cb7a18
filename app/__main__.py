import os
import json
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from .world_client import Client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from .logic import process_ticket, process_approval

class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "version": os.environ.get("APP_VERSION", "0.0.1")}).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == '/deliver':
            content_length = int(self.headers['Content-Length'])
            body = json.loads(self.rfile.read(content_length))
            
            self.handle_delivery(body)
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            # Minimal summary as required
            self.wfile.write(json.dumps({"status": "handled", "summary": "Processed"}).encode())
        else:
            self.send_error(404)

    def handle_delivery(self, body):
        client = Client(os.environ["WORLD_URL"], os.environ["APP_TOKEN"])
        request_id = body.get("request_id")
        kind = body.get("kind")
        payload = body.get("payload")

        logger.info(f"Handling {kind} for {request_id}")

        if kind == 'ticket.created':
            process_ticket(client, payload["ticket_id"], request_id, body["virtual_now"])
        elif kind == 'approval.decided':
            process_approval(client, payload["approval_id"], payload["decision"], request_id, body["virtual_now"])

def run():
    port = int(os.environ.get("PORT", 8799))
    server = HTTPServer(('127.0.0.1', port), RequestHandler)
    logger.info(f"Starting server on port {port}")
    server.serve_forever()

if __name__ == "__main__":
    run()
