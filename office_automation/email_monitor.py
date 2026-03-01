import os
import pickle
import json
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import base64
import database
import time
import sys

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Adjust path to where credentials.json actually is (parent directory based on prev context)
CREDENTIALS_PATH = os.path.join(os.path.dirname(BASE_DIR), 'credentials.json')
TOKEN_PATH = os.path.join(BASE_DIR, 'token.json')
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly', 'https://www.googleapis.com/auth/gmail.modify']

def get_gmail_service():
    creds = None
    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_PATH):
                print(f"[ERROR] credentials.json not found at {CREDENTIALS_PATH}")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(TOKEN_PATH, 'wb') as token:
            pickle.dump(creds, token)

    return build('gmail', 'v1', credentials=creds)

def parse_email_to_ticket(service):
    # Get Unread Messages
    results = service.users().messages().list(userId='me', labelIds=['INBOX'], q="is:unread").execute()
    messages = results.get('messages', [])

    if not messages:
        print("No new emails.")
        return

    print(f"Found {len(messages)} new emails. Processing...")

    for message in messages:
        msg = service.users().messages().get(userId='me', id=message['id']).execute()
        
        # Extract Headers
        headers = msg['payload']['headers']
        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
        sender = next((h['value'] for h in headers if h['name'] == 'From'), "Unknown")
        
        print(f"📧 Processing Email from {sender}: {subject}")
        
        # Identify Issue Type
        subject_lower = subject.lower()
        role = "Tech" # Default
        if "payment" in subject_lower or "bill" in subject_lower:
            role = "Accounts"
        elif "order" in subject_lower:
            role = "Dispatch"
            
        # Create Ticket
        ticket_id, assigned_name = database.create_ticket(sender, role + " Issue", subject, role, source='Email')
        print(f"✅ Ticket #{ticket_id} created -> Assigned to {assigned_name}")
        
        # Mark as Read
        service.users().messages().modify(userId='me', id=message['id'], body={'removeLabelIds': ['UNREAD']}).execute()

def monitor_emails():
    print("Starting Email Monitor... (Press Ctrl+C to stop)")
    service = get_gmail_service()
    if not service:
        return

    while True:
        try:
            parse_email_to_ticket(service)
            time.sleep(10) # Check every 10 seconds
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == '__main__':
    monitor_emails()
