import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/calendar'
]

def get_gmail_service():
    token_path = '/workspace/secrets/token.json'
    if not os.path.exists(token_path):
        raise FileNotFoundError("token.json not found. Run auth_google.py first.")
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    return build('gmail', 'v1', credentials=creds)

def get_latest_emails(max_results=5):
    """Safely fetches metadata for the latest N unread emails."""
    try:
        service = get_gmail_service()
        # Query for unread messages in the inbox
        results = service.users().messages().list(userId='me', maxResults=max_results, q="is:unread").execute()
        messages = results.get('messages', [])

        if not messages:
            return "No recent unread emails found."

        email_list = []
        for msg in messages:
            # Fetch only the headers to protect full body exposure during triage
            msg_data = service.users().messages().get(
                userId='me', 
                id=msg['id'], 
                format='metadata', 
                metadataHeaders=['Subject', 'From']
            ).execute()
            
            headers = msg_data.get('payload', {}).get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            from_user = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown Sender')
            email_list.append(f"- From: {from_user}\n  Subject: {subject}")

        return "\n".join(email_list)
    except HttpError as error:
        return f"An API error occurred: {error}"

if __name__ == '__main__':
    print("--- Testing Gmail Read-Only Connection ---")
    print(get_latest_emails(5))