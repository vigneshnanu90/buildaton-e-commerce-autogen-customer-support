# Backup: AutoGen implementation of the support agents

The agents were first built with **AutoGen 0.7.5** (a `Swarm` of three `AssistantAgent`s with handoffs).
They were replaced by a **CrewAI** implementation with the same behaviour. This folder keeps a copy of
the AutoGen version for reference; it is not imported or run by the app.

| File | What it was |
|---|---|
| `backend/app/agents/team.py` | Prompts and the `Swarm` (Managing → Order / Support, handoffs) |
| `backend/app/agents/runner.py` | Runs the Swarm for one message and turns the messages into a `ChatResponse` |
| `backend/app/agents/tools.py` | The tool functions (unchanged in the CrewAI version except the docstring header) |
| `backend/tests/test_agents.py` | Agent tests with AutoGen's `ReplayChatCompletionClient` |
| `backend/requirements.txt` | Dependencies with `autogen-agentchat` / `autogen-ext[openai]` 0.7.5 |
| `backend/README.md` | The backend README as it was for the AutoGen version |

## Restoring it

The complete working tree of the AutoGen version is also on the git branch
`backup/autogen-implementation` (commit `c07d0f6`). To go back:

```bash
git checkout backup/autogen-implementation -- backend/app/agents backend/tests/test_agents.py backend/requirements.txt
cd backend && .venv/Scripts/pip install -r requirements.txt   # Windows; bin/pip elsewhere
```

or copy the files in this folder over `backend/`.
