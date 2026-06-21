import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/calendar'
]

def get_drive_service():
    token_path = '/workspace/secrets/token.json'
    if not os.path.exists(token_path):
        raise FileNotFoundError("token.json not found. Run auth_google.py first.")
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    return build('drive', 'v3', credentials=creds)

def list_recent_files(max_results=5):
    """Safely lists the names and timestamps of the most recently modified files."""
    try:
        service = get_drive_service()
        results = service.files().list(
            pageSize=max_results,
            orderBy="modifiedTime desc",
            fields="files(id, name, modifiedTime)"
        ).execute()
        files = results.get('files', [])

        if not files:
            return "No files found in Google Drive."

        file_list = []
        for f in files:
            file_list.append(f"- {f['name']} (Last Modified: {f['modifiedTime']})")
        return "\n".join(file_list)
    except HttpError as error:
        return f"An API error occurred: {error}"

if __name__ == '__main__':
    print("--- Testing Google Drive Read-Only Connection ---")
    print(list_recent_files(5))