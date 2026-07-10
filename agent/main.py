"""
Core Execution Agent Loop. Uses LiteLLM to handle state-less or stateful tool tracking loops.
"""

import os
import json
from litellm import completion
from datetime import datetime
from fastapi import FastAPI, Request, BackgroundTasks
import uvicorn

# Import schemas and tool maps from centralized registry
from tools.registry import tools_schema, AVAILABLE_TOOLS
from tools.whatsapp import send_whatsapp_message

# Environment setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists("/workspace/agent"):
    BASE_DIR = "/workspace/agent"

# Load persona baseline
with open(os.path.join(BASE_DIR, "soul.md"), "r") as f:
    system_prompt = f.read()

def execute_tool_call(tool_call) -> dict:
    """Executes a single tool call requested by the LLM and returns the message block."""
    tool_name = tool_call.function.name
    print(f"🔧 Tool Execution Triggered: {tool_name}")
    
    if tool_name not in AVAILABLE_TOOLS:
        error_msg = f"❌ Error: Unknown tool {tool_name}"
        print(error_msg)
        return error_msg
        
    try:
        tool_args = json.loads(tool_call.function.arguments) if tool_call.function.arguments else {}
        tool_output = AVAILABLE_TOOLS[tool_name](**tool_args)
        return str(tool_output)
    except Exception as e:
        return f"Error executing {tool_name}: {str(e)}"

def run_agent_loop(user_prompt: str) -> str:
    """Continuous orchestration loop providing current timestamp awareness."""
    
    # Inject current date context dynamically so the model can accurately map "today" or "yesterday"
    current_time_context = f"\n\nCurrent Absolute Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    messages = [
        {"role": "system", "content": system_prompt + current_time_context},
        {"role": "user", "content": user_prompt}
    ]
    
    while True:
        print("🧠 Thinking...")
        response = completion(
            model="gemini/gemini-2.5-flash",
            messages=messages,
            tools=tools_schema,
            tool_choice="auto"
        )
        
        response_message = response.choices[0].message
        
        # Scenario A: The model requires tool execution
        if response_message.get("tool_calls"):
            # Sanitize assistant message to raw dictionaries to completely prevent downstream Pydantic validation loops
            assistant_msg = {
                "role": "assistant",
                "content": response_message.content or "",
                "tool_calls": [
                    {
                        "id": str(tc.id),
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    } for tc in response_message["tool_calls"]
                ]
            }
            messages.append(assistant_msg)
            
            # Synchronously execute all requested tool calls in parallel/sequence
            for tool_call in response_message["tool_calls"]:
                output = execute_tool_call(tool_call)
                
                messages.append({
                    "role": "tool",
                    "name": tool_call.function.name,
                    "tool_call_id": str(tool_call.id),
                    "content": output
                })
            
            print("🧠 Analyzing tool results...")
            continue
            
        # Scenario B: No more tool calls required; finalize response
        return response_message.content

# --- WEBHOOK LISTENER ENGINE ---
app = FastAPI()

# An in-memory cache to store IDs of messages Sam sends out.
# (For a production system, this could eventually be backed by your Redis container)
SENT_MESSAGES_CACHE = set()

def clean_phone_number(phone: str) -> str:
    """Removes all non-digit characters from a phone number."""
    if not phone:
        return ""
    return "".join(c for c in phone if c.isdigit())

def process_incoming_prompt(text: str):
    """Runs the core agent loop in the background so the webhook doesn't timeout."""
    print(f"\n📲 INCOMING WHATSAPP PROMPT: {text}")
    try:
        agent_output = run_agent_loop(text)
        print(f"\n✅ SAM FINISHED: {agent_output}")
        
        if agent_output:
            # 1. Send the message and capture its unique ID
            msg_id = send_whatsapp_message(agent_output)
            
            # 2. Store the ID in our cache so we ignore it when it loops back as a webhook
            if msg_id and not any(msg_id.startswith(p) for p in ["Success", "Failed", "Network", "Error"]):
                SENT_MESSAGES_CACHE.add(msg_id)
            
    except Exception as e:
        error_msg = f"❌ Core loop crashed: {e}"
        print(error_msg)
        msg_id = send_whatsapp_message("System Error: I encountered a critical fault. Check logs.")
        if msg_id and not any(msg_id.startswith(p) for p in ["Success", "Failed", "Network", "Error"]):
            SENT_MESSAGES_CACHE.add(msg_id)

@app.post("/webhook")
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks):
    """Receives payloads instantly from Evolution API."""
    try:
        payload = await request.json()
        
        if payload.get("event") == "messages.upsert":
            data = payload.get("data", {})
            msg_info = data.get("key", {})
            msg_body = data.get("message", {})

            msg_id = msg_info.get("id")
            remote_jid = msg_info.get("remoteJid")
            from_me = msg_info.get("fromMe", False)
            push_name = data.get("pushName")
            
            text = msg_body.get("conversation") or msg_body.get("extendedTextMessage", {}).get("text")
            
            print(f"📩 Webhook received - Msg ID: {msg_id} | RemoteJid: {remote_jid} | FromMe: {from_me} | PushName: {push_name} | Text: {text}")

            # 1. LOOP CHECK: If the incoming message ID is in our sent cache,
            # it's an outbound reply from Sam. Remove it from cache and skip.
            if msg_id in SENT_MESSAGES_CACHE:
                SENT_MESSAGES_CACHE.remove(msg_id)
                print(f"⏭️ Ignoring bot reply message (ID: {msg_id})")
                return {"status": "ignored_bot_response"}

            # 2. Extract phone number part from remote_jid and compare against USER_PHONE_NUMBER
            user_phone = os.getenv("USER_PHONE_NUMBER")
            if not user_phone:
                print("⚠️ USER_PHONE_NUMBER is not set in the environment. Skipping webhook verification.")
                return {"status": "ignored_missing_config"}
                
            remote_number = remote_jid.split("@")[0] if remote_jid and "@" in remote_jid else remote_jid
            if clean_phone_number(remote_number) != clean_phone_number(user_phone):
                print(f"⏭️ Ignoring message: Chat with {remote_jid} is not the configured user {user_phone}.")
                return {"status": "ignored_non_user_chat"}

            # 3. Extract the text and process if it's a genuine user message
            if text:
                background_tasks.add_task(process_incoming_prompt, text)
                
    except Exception as e:
        print(f"Webhook parsing error: {e}")

    return {"status": "received"}

if __name__ == "__main__":
    print("🎧 Sam is awake and listening on internal port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)