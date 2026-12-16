# Learnings for this change

| Date | Role | Type | What happened | Rule learned | Owner | Helps whom | Repeat? |
|---|---|---|---|---|---|---|---|
| 2026-12-16 | Codex | Mistake caught | A route guard assumed every handler response must be below 400, contradicting the assigned requirement to return an error on a failed unsubscribe write. | Keep 404 reserved for missing routes; test failed writes with the real PHP handler and assert the unchanged row stays eligible. Fix: https://github.com/dk-forge/todo/issues/3606 Status: open until review and deployed verification. | Codex | Subscriber route authors | no |
| 2026-12-16 | Codex | Mistake caught | The PR initially used Closes although deployed browser and Sentry evidence were still pending; approval review rejected retaining that claim. | Use Refs until the full Done evidence exists. Fix: https://github.com/dk-forge/ai-layoff-tracker/pull/874 Status: open until independent verification. | Codex | PR handoff authors | no |
