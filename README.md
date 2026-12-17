# prism-chat

A tiny Python client for **CoreSight Prism** - the OpenAI-compatible chat
gateway (model name `prism`). One dependency (`requests`), three methods, and a
small history helper.

```
Base URL: https://prism-gateway-proxy.tegsg1965.workers.dev/v1
Model:    prism
Auth:     Authorization: Bearer <your key>
```

## Install

From GitHub:

```bash
pip install git+https://github.com/dev-stack12692/prism-chat-sdk
```

No install needed if you prefer one file: copy `prism.py` into your project and
`from prism import PrismClient`.

## Get an API key

Open the dashboard, click **Create key**, and copy the key immediately - it is
shown only once.

```
https://8081-dad57c70-9103-4f18-a351-f5e62781dc68.daytonaproxy01.eu/admin
```

Then either pass it in code or set it once in your shell:

```bash
export PRISM_API_KEY="sk-prism-..."
```

## Quick start

```python
from prism_chat import PrismClient

client = PrismClient()                      # reads PRISM_API_KEY
print(client.chat("Hello"))
```

Pass the key directly if you keep it in a config file:

```python
client = PrismClient(api_key="sk-prism-...")
```

### Streaming

```python
for piece in client.stream("Write a haiku about monsoon"):
    print(piece, end="", flush=True)
```

### Models

```python
print(client.model_ids())      # ['prism']
print(client.models())         # full dicts from /v1/models
```

### Chat history

`Chat` keeps the conversation for you:

```python
from prism_chat import Chat

chat = Chat(system="You are a terse assistant.")
print(chat.ask("My name is Swapnendu."))
print(chat.ask("What is my name?"))     # it remembers

chat.reset()                            # start over, keep the system prompt
```

`chat.stream("...")` yields the reply piece by piece and still stores the whole
reply in the history.

### Extra parameters

Anything OpenAI-style can be passed through:

```python
client.chat("Say OK", temperature=0, max_tokens=20)
full = client.chat_full("Say OK")       # whole response dict, including usage
print(full["usage"])
```

`model=` and `base_url=` are per-client (or per-call for `model`):

```python
client = PrismClient(model="prism",
                     base_url="https://prism-gateway-proxy.tegsg1965.workers.dev/v1")
```

## Errors

```python
from prism_chat import PrismAPIError, PrismError

try:
    client.chat("Hello")
except PrismAPIError as e:
    print(e.status, e.code, e)      # 401, invalid_api_key, ...
except PrismError as e:
    print("client problem:", e)     # e.g. no API key set
```

`PrismAPIError` carries `.status`, `.code` and `.body`. A revoked key answers
`401` immediately.

## Notes

- Streaming uses server-sent events; `stream()` yields text deltas only.
- The client is synchronous. Wrap it in a thread or `asyncio.to_thread` if you
  need it inside async code.
- The model mirrors the language you write in, and can slip into Hinglish even
  for short English prompts. To pin it to English, send a system message:
  `client.chat("Hi", system="Always answer in English.")`
- No retries are done for you; catch `PrismAPIError` and retry on 429 or 5xx.

## License

MIT (c) 2026 Swapnendu Mal
