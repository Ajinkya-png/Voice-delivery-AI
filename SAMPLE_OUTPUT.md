# Sample Output — What the System Actually Returns

## Demo

[Watch the full demo video](assets/solution.mp4)

The demo walks through a complete call — customer placing an order, agent handling the conversation, tool calls firing in the background, and the order being confirmed.

---

This file shows real-world examples of what each part of the system returns when it's running. Useful for debugging, demos, or just understanding what's happening under the hood.

---

## Server startup

When you run `python -m uvicorn app.main:app --reload --port 8000`, you should see:

```
INFO:     Will watch for changes in these directories: ['D:\\...\\Food_Delivery_bot']
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:app.main:Database tables created / verified
INFO:app.orchestration.state_manager:StateManager initialised — cleanup task scheduled
INFO:app.main:Environment: development
INFO:app.main:LLM provider: anthropic / claude-3-sonnet-20241022
INFO:app.main:Public base URL: https://abcd-1234.ngrok.io
INFO:app.main:Startup complete
```

If `Public base URL` shows `http://localhost:8000`, you haven't set `PUBLIC_BASE_URL` in `.env` yet. Twilio webhooks won't work until that's a real public URL.

---

## GET /

```json
{
  "message": "Food Delivery Voice AI backend running successfully.",
  "environment": "development"
}
```

---

## GET /api/v1/voice/health

```json
{
  "status": "healthy",
  "timestamp": "2025-08-14T10:32:05.123Z",
  "services": {
    "database": "ok",
    "redis": "ok"
  }
}
```

---

## GET /api/v1/voice/test-twilio

When credentials are valid:
```json
{
  "status": "ok",
  "account_sid": "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "phone_number": "+12025550123",
  "public_url": "https://abcd-1234.ngrok.io"
}
```

When credentials are wrong (401):
```json
{
  "status": "error",
  "detail": "Authentication failed. Check TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN."
}
```

---

## GET /api/v1/voice/test-integrations

Tests all external service connections at once:

```json
{
  "deepgram": {
    "status": "ok",
    "model": "nova-2"
  },
  "elevenlabs": {
    "status": "ok",
    "voice": "Rachel"
  },
  "stripe": {
    "status": "simulation",
    "note": "No real key configured — using mock payment mode"
  },
  "llm": {
    "status": "ok",
    "provider": "anthropic",
    "model": "claude-3-sonnet-20241022"
  }
}
```

If Stripe shows `"status": "ok"` instead of `"simulation"`, your `STRIPE_SECRET_KEY` is set correctly.

---

## POST /api/v1/voice/incoming-call

This is the Twilio webhook. Twilio sends a form POST when someone calls your number. The system responds with TwiML (XML that tells Twilio what to do).

**Twilio sends:**
```
CallSid=CA1234567890abcdef
From=+14155551234
To=+12025550123
CallStatus=ringing
```

**System responds with TwiML:**
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Say voice="Polly.Joanna">
    Welcome to Food Delivery AI. I'm here to help you place an order or check on a delivery. How can I help you today?
  </Say>
  <Record
    action="/api/v1/voice/process-speech"
    method="POST"
    maxLength="10"
    playBeep="false"
    trim="trim-silence"
  />
</Response>
```

A new session is also created in Redis with the call SID as key.

---

## GET /api/v1/voice/debug-sessions

Shows all active call sessions in memory:

```json
{
  "active_sessions": 2,
  "sessions": [
    {
      "session_id": "CA1234567890abcdef",
      "caller": "+14155551234",
      "current_agent": "customer_order_agent",
      "order_items": [
        {
          "item_id": "item-1",
          "name": "Margherita Pizza",
          "price": 9.99,
          "quantity": 2,
          "subtotal": 19.98
        }
      ],
      "started_at": "2025-08-14T10:15:00Z",
      "last_activity": "2025-08-14T10:17:42Z"
    },
    {
      "session_id": "CA9876543210fedcba",
      "caller": "+16505559999",
      "current_agent": "support_agent",
      "order_items": [],
      "started_at": "2025-08-14T10:18:00Z",
      "last_activity": "2025-08-14T10:19:10Z"
    }
  ]
}
```

---

## Tool calls during a conversation

When the LLM decides to call a tool, it shows up in logs like this:

```
INFO:app.agents.customer_order_agent: Tool call: get_customer_profile(phone_number="+14155551234")
INFO:app.tools.customer_tools: Customer found: id=uuid-xxx, name=John Smith (returning customer)
INFO:app.agents.customer_order_agent: Tool call: search_menu(query="pizza", restaurant_id=None)
INFO:app.agents.customer_order_agent: Tool call: add_to_order(item_id="item-1", quantity=2)
INFO:app.agents.customer_order_agent: Tool call: calculate_total()
```

The `calculate_total` tool returns:
```json
{
  "subtotal": 19.98,
  "delivery_fee": 0.00,
  "service_fee": 2.00,
  "tax": 1.60,
  "total": 23.58,
  "currency": "USD"
}
```

(Delivery is free over $25. This order is $19.98, so delivery fee applies — $5.00 in that case.)

---

## Placing an order

When `place_order` is called:

```json
{
  "success": true,
  "order_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "total_amount": 23.58,
  "estimated_delivery_time": "30-45 minutes",
  "confirmation_number": "F47AC10B"
}
```

The agent then speaks something like:
> "Your order is confirmed! Confirmation number F47AC10B. Two margherita pizzas for $23.58. Estimated delivery in 30-45 minutes. Can I help you with anything else?"

---

## What a full call flow looks like (log trace)

```
[10:15:01] Incoming call from +14155551234 (CA1234567890abcdef)
[10:15:01] Session created — routing to customer_order_agent
[10:15:02] TwiML sent: welcome message + recording started
[10:15:08] Audio received — sending to Deepgram STT
[10:15:09] Transcription: "hi i want to order a large margherita pizza"
[10:15:09] Sending to Claude (claude-3-sonnet-20241022)
[10:15:10] Tool call: get_customer_profile("+14155551234") → returning customer, John
[10:15:10] Tool call: search_menu(query="margherita pizza") → 1 result
[10:15:11] Tool call: add_to_order(item_id="item-1", quantity=1)
[10:15:11] Claude response: "Found it! Margherita pizza for $9.99. Want to add it to your order?"
[10:15:11] Sending to ElevenLabs TTS (voice: Rachel)
[10:15:12] Audio streamed back to caller via Twilio
[10:15:18] Customer: "yes and also add extra cheese"
[10:15:19] Tool call: add_to_order(item_id="item-1", customizations={"extra_cheese": true})
...
[10:18:44] Tool call: place_order(payment_method_id="pm_mock_123")
[10:18:44] Order placed: F47AC10B — $14.99
[10:18:45] Handing off to restaurant_agent
[10:18:45] Tool call: notify_restaurant(order_id="f47ac10b-...")
[10:19:00] Call ended — session cleaned up after 60s TTL
```

---

## Payment simulation output

With no real Stripe key, every payment goes through mock mode:

```
INFO:app.services.payment_service: Stripe API key not configured — payment simulation mode active
INFO:app.services.payment_service: Using payment simulation mode
INFO:app.services.payment_service: Created mock PaymentIntent pi_mock_a3f2b1c4 for amount 1499 usd
```

Response from `create_payment_intent`:
```json
{
  "success": true,
  "payment_intent": {
    "id": "pi_mock_a3f2b1c4",
    "client_secret": "pi_mock_a3f2b1c4_secret",
    "status": "requires_payment_method",
    "amount": 1499,
    "currency": "usd"
  }
}
```

---

## Prometheus metrics (GET /metrics)

```
# HELP http_requests_total Total HTTP requests
# TYPE http_requests_total counter
http_requests_total{method="POST",handler="/api/v1/voice/incoming-call",status="200"} 47.0
http_requests_total{method="GET",handler="/api/v1/voice/health",status="200"} 120.0

# HELP active_call_sessions Number of active call sessions
# TYPE active_call_sessions gauge
active_call_sessions 3.0

# HELP call_duration_seconds Call duration in seconds
# TYPE call_duration_seconds histogram
call_duration_seconds_bucket{le="30.0"} 12.0
call_duration_seconds_bucket{le="60.0"} 31.0
call_duration_seconds_bucket{le="120.0"} 44.0
call_duration_seconds_bucket{le="+Inf"} 47.0
```

---

## Common errors and what they mean

| Error | Cause | Fix |
|---|---|---|
| `AttributeError: module 'openai' has no attribute 'ChatCompletion'` | Old OpenAI v0 API call | Already fixed — `llm_service.py` now uses the v1 client |
| `Stripe authentication failed` | Wrong or missing Stripe key | Set `STRIPE_SECRET_KEY` in `.env` |
| `Address not in delivery area` | `verify_address` only accepts test streets | Stub — replace with a real geocoding API |
| `Customer not identified` | `place_order` called before customer lookup | Agent should call `get_customer_profile` first |
| `Tool utils_audio not found` | Bad import in orchestrator | Already fixed — imports from `stt_service` now |
| Redis connection refused | Redis container not running | `docker run -d --name redis -p 6379:6379 redis:7-alpine` |
| Postgres connection refused | DB container not running | `docker run -d --name postgres ...` |
