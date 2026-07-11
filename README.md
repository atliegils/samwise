# 🤖 Sam — Personal AI Agent

Sam is a self-hosted, personal AI agent that runs in a Docker container and communicates via **WhatsApp**. It is powered by **Google Gemini 2.5 Flash** (via LiteLLM) and can access tools for Google Workspace, cloud storage, local Obsidian notes, and self-scheduling.

---

## Services

Sam runs as a multi-container Docker application:

*   **`sam`**: The Python FastAPI agent application.
*   **`whatsapp-gateway`**: evolution-api gateway linking WhatsApp to the agent webhook.
*   **`postgres`** & **`redis`**: Database and cache for the WhatsApp gateway.

---

## Tools

Sam can invoke the following tools:

*   `get_upcoming_events`: Google Calendar queries.
*   `get_latest_emails`: Gmail retrieval.
*   `list_recent_files`: Google Drive file listing.
*   `create_obsidian_note`: Obsidian note management.
*   `read_live_location` / `read_daily_logs`: Retrieves location, telemetry, and log data from GCS.
*   `send_whatsapp_message`: Dispatches WhatsApp replies to the user.
*   `schedule_run`: Allows Sam to schedule future executions of himself (uses APScheduler).

---

## Lifecycle & Memory

Sam is equipped with autonomous lifecycle hooks to help him grow in capability and build a personal knowledge vault:

1. **Reactive Mode**: Responds directly to incoming WhatsApp messages.
2. **Reflection Mode**: Fired automatically after every WhatsApp conversation. Sam runs a silent, internal reflection cycle (without WhatsApp send access) to decide what details to save in his Obsidian vault or if he should schedule follow-up actions.
3. **Scheduled Mode**: Initiated when a scheduled job triggers. Sam wakes up with an internal prompt detailing the reason he scheduled the run, allowing him to check on tasks or proactively message you before calendar events.

---

## Project Structure

```
personal-agent/
├── agent/             # Core agent application and tools
│   ├── main.py        # Webhook server, scheduler setup, and LLM loop
│   ├── soul.md        # Agent persona/prompt definition and autonomous lifecycle rules
│   └── tools/         # Individual tool integrations (including schedule_tool.py)
├── vault/             # Obsidian vault used by Sam for memory/logs
│   └── Sam/
│       └── .scheduler.db # SQLite database persisting scheduled runs
├── secrets/           # GCP service account JSON key storage
└── docker-compose.yml # Orchestrates all services
```

---

## LLM Engine: Vertex AI vs. Google AI Studio vs. Local Models

Sam uses **LiteLLM** to interface with generative models. By default, Sam is configured to use **Vertex AI** (`vertex_ai/gemini-2.5-flash`), running against your Google Cloud project.

### Comparison & Implications

| Feature / Metric | **Vertex AI (GCP)** (Current Setup) | **Google AI Studio** (Direct Gemini) | **Local Models** (e.g., Ollama / Llama) |
| :--- | :--- | :--- | :--- |
| **Model ID** | `vertex_ai/gemini-2.5-flash` | `gemini/gemini-2.5-flash` | `ollama/llama3` or similar |
| **Authentication** | Service Account JSON key (`GOOGLE_APPLICATION_CREDENTIALS`) & IAM Roles (`roles/aiplatform.user`) | API Key (`GEMINI_API_KEY`) | Local HTTP API endpoint (no auth needed) |
| **Rate Limits & Quota** | Pay-as-you-go (enterprise tier). Extremely high and adjustable quota. Does not hit rate limit crashes during reflection/conversation loops. | Free tier has strict limits (e.g., 5 RPM for Gemini 2.5 Flash), causing reflection/agent loops to crash with `429 Quota Exceeded`. | No external rate limits. Completely dependent on local hardware compute capacity. |
| **Billing & Costs** | Pay-as-you-go based on token usage. Billed directly to your GCP project billing account. | Free tier is free of charge. Paid tier available via AI Studio billing. | 100% free of external usage fees. |
| **Privacy & Security** | Private and secure inside your Google Cloud project boundary; subject to GCP data governance policies. | Subject to Google AI Studio Terms of Service. | Fully local. Zero data leaves your host machine. |
| **Hardware Requirements** | Zero local GPU requirements (runs in cloud). | Zero local GPU requirements (runs in cloud). | Heavy requirements. Needs a dedicated GPU with high VRAM for acceptable response speed and context window. |
| **Capabilities** | State-of-the-art context window and reasoning capabilities for complex tool-use loops. | Same as Vertex AI. | Varies by model size. Smaller local models struggle with reliable structured JSON/tool-use and long system prompts. |

### Configuration

To run under Vertex AI, make sure you have:
1. Enabled the **Vertex AI API** (`aiplatform.googleapis.com`) on your GCP project.
2. Granted the **Vertex AI User** (`roles/aiplatform.user`) role to your service account.
3. Configured the project details in your `.env` file:
   ```env
   VERTEXAI_PROJECT="your-gcp-project-id"
   VERTEXAI_LOCATION="us-central1"
   GOOGLE_APPLICATION_CREDENTIALS="/workspace/secrets/gcs_key.json"
   ```

