# hermes-agent × inkling-small

Config recipe for pointing a [hermes-agent](https://github.com/NousResearch/hermes-agent)
at this deployment. Everything here was found by breaking it first.

## Provider block

In `~/.hermes/config.yaml`, either direct to the serving node or through your own
OpenAI-compatible gateway:

```yaml
providers:
  sparkle:                      # name it what you like; shows in the model picker
    api: https://<your-endpoint>/v1
    api_key: <bearer accepted by your endpoint>
    default_model: inkling-small
    context_length: 1048576     # hermes can't discover this — /v1/models carries no ctx field
    name: sparkle
```

Without `context_length`, hermes guesses conservatively (256K) and compacts context 4× too
early. Also seedable per-endpoint in `~/.hermes/context_length_cache.yaml`:

```yaml
context_lengths:
  inkling-small@https://<your-endpoint>/v1: 1048576
```

## Switching to it

```bash
hermes chat --provider sparkle
```

Then confirm via the in-TUI model picker. In hermes v0.19.0 the `--provider` flag resolved
flakily for us (sessions silently stayed on the default model — we caught it in Langfuse
traces, not in the UI); the picker switch is reliable. Trust traces, not the status bar.

## The three integration rules

1. **Output budget.** Inkling reasons before it answers, and the thinking streams as
   `reasoning_content` — which the hermes TUI does not render for custom providers. A long
   think looks like a hang. It isn't; check the serving logs. Give the endpoint a generous
   `max_tokens` ceiling (we run 16384 server-side) and expect hermes's continuation machinery
   (`finish_reason='length'` → "requesting continuation") to fire on long answers.
2. **Tool calls need the declaration to arrive.** hermes sends OpenAI `tools`; the engine's
   `--tool-call-parser inkling` converts the model's native tool tokens into `tool_calls`
   only when that declaration reaches it. Any middlebox that strips unknown request fields
   breaks this in a distinctive way: the model emits
   `<|message_model|>…<|content_invoke_tool_json|>{…}<|end_message|>` as visible text.
   If you see that, your gateway is eating the `tools` field.
3. **Multi-turn tool loops** send `role: "tool"` messages and assistant turns with
   `null` content + `tool_calls`. Gateways with strict message schemas 422 on these.

## Expectations

First turn in a session prefils the full agent preamble (tens of thousands of tokens for a
tool-heavy hermes) and then thinks — tens of seconds before visible output at ~15–35 tok/s
depending on how predictable the text is. Structured tool-call turns are the fast path.
Agent traffic accept-rate on this stack measured ~0.1–0.16 on preamble-heavy turns vs 0.49
on the continuation probe — telemetry via `GET /server_info` if you want to tune block size
for your traffic.
