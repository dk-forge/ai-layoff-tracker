# Learnings for this change

| Date | Role | Type | What happened | Rule learned | Owner | Helps whom | Repeat? |
|---|---|---|---|---|---|---|---|
| 2026-12-16 | Codex | Mistake caught | A route guard assumed every handler response must be below 400, contradicting the assigned requirement to return an error on a failed unsubscribe write. | Keep 404 reserved for missing routes; test failed writes with the real PHP handler and assert the unchanged row stays eligible. Fix: https://github.com/dk-forge/todo/issues/3606 Status: open until review and deployed verification. | Codex | Subscriber route authors | no |
