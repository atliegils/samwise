import os
import datetime
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# The exact same scope list used to generate your token
SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/calendar'
]

def get_calendar_service():
    """Helper to initialize the Google Calendar API client."""
    token_path = '/workspace/secrets/token.json'
    
    if not os.path.exists(token_path):
        raise FileNotFoundError("token.json not found. Please run auth_google.py first.")
        
    creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    service = build('calendar', 'v3', credentials=creds)
    return service

def get_upcoming_events(max_results=5):
    """Safely reads and returns the next N upcoming events from your primary calendar."""
    try:
        service = get_calendar_service()
        
        # 'Z' indicates UTC time format required by Google API
        now = datetime.datetime.utcnow().isoformat() + 'Z'
        
        print(f"Fetching the next {max_results} upcoming events...")
        events_result = service.events().list(
            calendarId='primary', 
            timeMin=now,
            maxResults=max_results, 
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        if not events:
            return "No upcoming events found."
            
        formatted_events = []
        for event in events:
            # Calendar events can be all-day (date) or specific times (dateTime)
            start = event['start'].get('dateTime', event['start'].get('date'))
            summary = event.get('summary', 'No Title')
            formatted_events.append(f"- {start}: {summary}")
            
        return "\n".join(formatted_events)

    except HttpError as error:
        return f"An API error occurred: {error}"

# Self-test block to run this file standalone
if __name__ == '__main__':
    print("--- Testing Calendar Read-Only Connection ---")
    results = get_upcoming_events(5)
    print("\nUpcoming Events:")
    print(results)