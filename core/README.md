# core/ — your app's core declarations + shared services

Two kinds of thing live here:

1. **`messages.py`** — your `/act` + `/sense` message vocabulary (the
   per-app registry, [spec §6](../docs)). **Always present.** `main.py`
   and your nodes import it: `from core.messages import MESSAGES`.
2. **Shared services** *(optional)* — modules that are **not nodes** (no
   supervised lifecycle) and **not surfaces** (no UI): domain logic,
   persistence, safety/permission checks, shared data models, helpers.

Unlike `app/` (the copied framework chassis — you don't edit it), this
is **your** code. Unlike `nodes/`, nothing here is started or restarted
by the supervisor.

Reference shape (JROS): `core/messages.py`, `core/memory.py`,
`core/safety.py`, `core/models.py`.
