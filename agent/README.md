# agent/ — the agent loop (optional)

For apps with an "agent brain" — a think → act → observe loop over a
model. If yours has one, give it its own home here instead of stuffing
it into a node. Recommended sub-structure (JROS's shape):

```
agent/
  loop/        the loop: inbox → think → tool dispatch → reply → memory
  adapters/    model backends (local LLM, API providers)
  personas/    identity / personality bundles
  prompts/     prompt assembly
  tools/       the tool registry the agent can call
```

The agent typically runs as a tier-1 node (it's still a NODE — wire it
in `jaeger.toml` with `factory = "agent.loop.agent:make_node"`), with
the modules above as its supporting code.

> Optional. Most apps are not agentic — delete this folder if yours isn't.
