"""
Core Execution Agent Loop. Uses LiteLLM to handle state-less or stateful tool tracking loops.
Now includes APScheduler for self-scheduled autonomous runs and a post-conversation reflection hook.
"""

import os
import json
import traceback
from litellm import completion
from datetime import datetime
from fastapi import FastAPI, Request, BackgroundTasks
from contextlib import asynccontextmanager
import uvicorn

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

# Import schemas and tool maps from centralized registry
from tools.registry import tools_schema, AVAILABLE_TOOLS, REFLECTION_TOOLS, reflection_tools_schema
from tools.whatsapp import send_whatsapp_message
from tools.schedule_tool import set_scheduler

# Environment setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists("/workspace/agent"):
    BASE_DIR = "/workspace/agent"

# Load persona baseline
with open(os.path.join(BASE_DIR, "soul.md"), "r") as f:
    system_prompt = f.read()

# --- SCHEDULER ENGINE ---
_db_user = os.environ["DB_USER"]
_db_password = os.environ["DB_PASSWORD"]
_db_name = os.environ["DB_NAME"]
SCHEDULER_DB_URL = f"postgresql://{_db_user}:{_db_password}@postgres:5432/{_db_name}?options=-csearch_path%3Dsam_scheduler"

scheduler = BackgroundScheduler(
    jobstores={
        'default': SQLAlchemyJobStore(url=SCHEDULER_DB_URL)
    },
    job_defaults={
        'coalesce': True,           # If multiple misfires, run only once
        'max_instances': 1,         # Don't stack concurrent runs
        'misfire_grace_time': 300,  # 5 minute grace window
    }
)


def execute_tool_call(tool_call, available_tools=None) -> dict:
    """Executes a single tool call requested by the LLM and returns the message block."""
    if available_tools is None:
        available_tools = AVAILABLE_TOOLS
        
    tool_name = tool_call.function.name
    raw_args = tool_call.function.arguments or "{}"
    print(f"\n🔧 Tool Execution Triggered: {tool_name}")
    print(f"   Args: {raw_args}")
    
    if tool_name not in available_tools:
        error_msg = f"❌ Error: Unknown tool '{tool_name}'"
        print(error_msg)
        return error_msg
        
    try:
        tool_args = json.loads(raw_args) if raw_args else {}
        tool_output = available_tools[tool_name](**tool_args)
        output_str = str(tool_output)
        # Log first 500 chars of output so container logs are navigable but informative
        preview = output_str[:500] + ("..." if len(output_str) > 500 else "")
        print(f"   ✅ {tool_name} returned: {preview}")
        return output_str
    except Exception as e:
        error_msg = f"Error executing {tool_name}: {type(e).__name__}: {e}"
        print(f"   ❌ {error_msg}")
        print(traceback.format_exc())
        return error_msg

def run_agent_loop(user_prompt: str, available_tools=None, tool_schemas=None) -> str:
    """Continuous orchestration loop providing current timestamp awareness.
    
    Args:
        user_prompt: The prompt to feed the agent.
        available_tools: Override tool map (e.g., for reflection runs with restricted tools).
        tool_schemas: Override tool schemas (must match available_tools).
    """
    if available_tools is None:
        available_tools = AVAILABLE_TOOLS
    if tool_schemas is None:
        tool_schemas = tools_schema
    
    # Inject current date context dynamically so the model can accurately map "today" or "yesterday"
    current_time_context = f"\n\nCurrent Absolute Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    
    messages = [
        {"role": "system", "content": system_prompt + current_time_context},
        {"role": "user", "content": user_prompt}
    ]
    
    while True:
        print("🧠 Thinking...")
        response = completion(
            model="vertex_ai/gemini-2.5-flash",
            messages=messages,
            tools=tool_schemas,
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
                output = execute_tool_call(tool_call, available_tools)
                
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


def execute_scheduled_run(reason: str, priority: str = "normal"):
    """Callback fired by APScheduler when a self-scheduled run is due.
    
    This runs Sam autonomously — no WhatsApp trigger, no user waiting.
    Sam has full tool access including WhatsApp (he may decide to message the user).
    """
    print(f"\n{'='*60}")
    print(f"⏰ SCHEDULED RUN FIRING | Priority: {priority}")
    print(f"📝 Reason: {reason}")
    print(f"{'='*60}")
    
    prompt = (
        f"[AUTONOMOUS SCHEDULED RUN]\n"
        f"You are waking up from a run you previously scheduled for yourself.\n"
        f"Priority: {priority}\n"
        f"Your reason for scheduling this run: {reason}\n\n"
        f"Act on this reason now. Use your tools as needed. "
        f"If you need to communicate something to Atli, use send_whatsapp_message. "
        f"Log what you did in your vault."
    )
    
    try:
        output = run_agent_loop(prompt)
        print(f"✅ Scheduled run completed. Output: {output}")
    except Exception as e:
        print(f"❌ Scheduled run failed: {type(e).__name__}: {e}")
        print(traceback.format_exc())


def run_reflection(user_text: str, agent_response: str):
    """Post-conversation reflection — Sam decides what to remember and what to schedule next.
    
    Runs with a restricted tool set: no WhatsApp (so Sam doesn't randomly message the user),
    but vault + schedule + read-only tools are available.
    """
    print("\n🪞 REFLECTION PHASE STARTING...")
    
    prompt = (
        f"[INTERNAL REFLECTION — DO NOT MESSAGE THE USER]\n"
        f"You just completed a conversation.\n"
        f"The user said: \"{user_text}\"\n"
        f"Your response was: \"{agent_response}\"\n\n"
        f"Now reflect privately. Consider:\n"
        f"1. Is there anything worth remembering from this conversation? "
        f"(People mentioned, places, preferences, relationships, plans)\n"
        f"2. Should you schedule a follow-up run? "
        f"(Check on something later, prepare for an upcoming event, etc.)\n"
        f"3. Should you update any existing notes in your vault?\n\n"
        f"Use your vault tools (create_obsidian_note) and schedule_run as appropriate. "
        f"You do NOT have access to WhatsApp during reflection — this is your private thinking time. "
        f"If there's nothing worth storing or scheduling, that's fine — just finish quietly."
    )
    
    try:
        output = run_agent_loop(
            prompt,
            available_tools=REFLECTION_TOOLS,
            tool_schemas=reflection_tools_schema
        )
        print(f"🪞 Reflection complete: {output}")
    except Exception as e:
        print(f"❌ Reflection failed: {e}")


# --- WEBHOOK LISTENER ENGINE ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start scheduler on app boot, shut it down on exit."""
    # Ensure the sam_scheduler schema exists before APScheduler tries to create its table
    from sqlalchemy import create_engine, text
    _safe_url = SCHEDULER_DB_URL.replace(_db_password, "***") if _db_password else SCHEDULER_DB_URL
    print(f"📡 Connecting to scheduler DB: {_safe_url}")
    _init_engine = create_engine(SCHEDULER_DB_URL)
    try:
        with _init_engine.connect() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS sam_scheduler"))
            conn.commit()
        print("✅ DB schema 'sam_scheduler' ensured.")
    except Exception as e:
        print(f"❌ DB schema init failed: {type(e).__name__}: {e}")
        print(traceback.format_exc())
        raise
    finally:
        _init_engine.dispose()

    # Wire up the schedule_run tool to our scheduler and callback
    set_scheduler(scheduler, execute_scheduled_run)
    scheduler.start()
    print(f"📅 Scheduler started. Job store: {SCHEDULER_DB_URL}")
    
    # Log any jobs that survived a restart
    existing_jobs = scheduler.get_jobs()
    if existing_jobs:
        print(f"📋 Restored {len(existing_jobs)} persisted scheduled job(s):")
        for job in existing_jobs:
            print(f"   ⏰ {job.id} → {job.next_run_time}")
    
    yield
    
    scheduler.shutdown(wait=False)
    print("📅 Scheduler shut down.")


app = FastAPI(lifespan=lifespan)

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
        
        # Sam is responsible for sending his own WhatsApp messages via the send_whatsapp_message tool.
        # The framework does not auto-send; Sam decides if and what to communicate.
        
        # Post-conversation reflection — Sam decides what to remember
        run_reflection(text, agent_output or "")
            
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

            # 2. Verify the message is from the configured user.
            # WhatsApp uses two JID formats:
            #   - @s.whatsapp.net: standard phone-based JID — we can compare against USER_PHONE_NUMBER
            #   - @lid: opaque "Linked ID" that does NOT contain the phone number
            # Additionally, fromMe=True means the message was sent by the account owner,
            # which is the canonical way a self-addressed personal assistant works.
            user_phone = os.getenv("USER_PHONE_NUMBER")
            if not user_phone:
                print("⚠️ USER_PHONE_NUMBER is not set in the environment. Skipping webhook verification.")
                return {"status": "ignored_missing_config"}

            is_from_me = from_me  # fromMe=True means sent by the account owner
            remote_number = remote_jid.split("@")[0] if remote_jid and "@" in remote_jid else remote_jid
            jid_type = remote_jid.split("@")[1] if remote_jid and "@" in remote_jid else ""
            phone_matches = clean_phone_number(remote_number) == clean_phone_number(user_phone)

            # Accept if: phone number matches (standard JID) OR it's a fromMe=True message
            # (covers @lid JIDs where the number is opaque, and self-addressed messages)
            if not (phone_matches or is_from_me):
                print(f"⏭️ Ignoring message: Chat with {remote_jid} (type={jid_type}) is not the configured user {user_phone}.")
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