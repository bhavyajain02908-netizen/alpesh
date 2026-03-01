import database
import time
import random

def process_message(sender, message):
    print(f"\n--- New Message from {sender} ---")
    print(f"Message: '{message}'")
    
    # 1. AI Logic (Simplified Rule-Based for Phase 1)
    message_lower = message.lower()
    
    valid_roles = []
    issue_type = "General"
    
    if "support" in message_lower or "not working" in message_lower or "issue" in message_lower:
        valid_roles = ["Tech", "Field Tech"]
        issue_type = "Support"
    elif "bill" in message_lower or "payment" in message_lower or "invoice" in message_lower:
        valid_roles = ["Accounts"]
        issue_type = "Accounts"
    elif "order" in message_lower or "delivery" in message_lower:
        valid_roles = ["Dispatch"]
        issue_type = "Dispatch"
    else:
        # Default to Management or Tech
        valid_roles = ["Tech"]
        
    # 2. Find Available Staff
    assigned_staff = None
    for role in valid_roles:
        staff = database.get_available_staff(role)
        if staff:
            assigned_staff = staff
            break
            
    # 3. Action
    if assigned_staff:
        # Check if create_ticket_internal exists, if not use create_ticket
        # database.py has create_ticket
        ticket_id, assigned_name = database.create_ticket(sender, issue_type, message, role)
        print(f"[AI Action] Ticket #{ticket_id} created.")
        print(f"[OK] Assigned to: {assigned_name} ({issue_type} Team)")
        # Simulation of WhatsApp sending
        print(f"[WhatsApp to {sender}]: 'Your ticket #{ticket_id} is assigned to {assigned_name}.'")
        print(f"[WhatsApp to {assigned_name}]: 'New Ticket: {message}. Please check.'")
    else:
        print("[WARN] AI Alert: No available staff found for this role!")

# Helper to expose create_ticket more easily if needed
def simulate_incoming_traffic():
    messages = [
        ("Client A", "My internet is not working"),
        ("Client B", "I need invoice for last month"),
        ("Client C", "Where is my order?"),
        ("Client D", "Router restart karne ke baad bhi nahi chal raha")
    ]
    
    for sender, msg in messages:
        process_message(sender, msg)
        time.sleep(1)

if __name__ == "__main__":
    print("Starting Office Bot...")
    simulate_incoming_traffic()
