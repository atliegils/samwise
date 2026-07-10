"""
Internal communication tool interfacing Sam with the Evolution API WhatsApp gateway.
"""

import os
import requests

def send_whatsapp_message(message: str) -> str:
    """
    Sends a WhatsApp message directly to the user's configured device.
    """
    # Pull configuration directly from centralized container environment
    base_url = os.getenv("WHATSAPP_API_URL", "http://whatsapp-gateway:8080")
    api_key = os.getenv("WHATSAPP_API_KEY")
    user_phone_number = os.getenv("USER_PHONE_NUMBER")
    
    if not api_key:
        return "Error: WHATSAPP_API_KEY environment variable is not set."
    if not user_phone_number:
        return "Error: USER_PHONE_NUMBER environment variable is not set."

    # Using the standardized instance name set up during container initialization
    instance_name = "personal-agent"
    url = f"{base_url}/message/sendText/{instance_name}"
    
    headers = {
        "Content-Type": "application/json",
        "apikey": api_key
    }
    
    payload = {
        "number": user_phone_number,
        "text": message
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code in [200, 201]:
            try:
                resp_json = response.json()
                msg_id = resp_json.get("key", {}).get("id")
                if msg_id:
                    return msg_id
            except Exception:
                pass
            return "Success: Message transmitted to user via WhatsApp."
        else:
            return f"Failed to send message. Gateway returned status {response.status_code}: {response.text}"
    except Exception as e:
        return f"Network exception while reaching WhatsApp gateway at {base_url}: {str(e)}"