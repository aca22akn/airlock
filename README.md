# Airlock

A local-first coding agent that keeps your code on your machine by default, and shows you exactly what leaves it and why.

## The problem

Engineers at data-locked companies (fintech, healthcare, defence, and plenty of regular orgs with strict data policies) often get zero AI coding assistance, because there is no middle ground between fully cloud and no AI at all. Airlock is that middle ground: a real tool-calling agent that runs entirely on local hardware, and only escalates to the cloud for genuinely general questions, redacting first, and logging every call so the privacy claim is provable, not just asserted.

## Architecture

User question
|
v
Gemma 4 (12B, local via Ollama) -- the decision-maker
|
|-- read_file / list_dir / grep -----> stays 100% local, never leaves the machine
|
'-- ask_gemini(question)
|
v
redact() -- a second local Gemma call strips file paths,
| identifiers, and business logic before anything
| is allowed out
v
Gemini 3.7 Flash (cloud, with Google Search grounding)
|
v
answer + sources, logged to audit_log.jsonl

FastAPI backend (main.py) exposes /task and /log, plus a live
browser dashboard showing every LOCAL vs OUTBOUND event in real time.


Every tool call is written to audit_log.jsonl, so at the end of a session you can show N tool calls, M escalations, 100% redacted before leaving the machine, as a fact, not a claim.

## Setup

git clone https://github.com/aca22akn/airlock.git
cd airlock
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull gemma4:12b

Create a .env file with:

GEMINI_API_KEY=your-key-here

Then run:

uvicorn main:app --reload

and open http://localhost:8000

## Why Gemini and Gemma together

Gemma runs the whole decision loop locally, so the default state of the system is nothing leaves the machine. Gemini 3.7 Flash is only called for genuinely general knowledge, with live Google Search grounding, so escalation is a real capability upgrade rather than a wrapper. The redaction step itself also runs on Gemma, so the privacy boundary is enforced locally rather than trusted to the cloud model's discretion.

## Future roadmap

- Configurable redaction policy per project instead of one fixed prompt
- A VS Code extension instead of a browser dashboard
- Per-teammate audit logs for shared codebases
- Local fine-tuning of the redaction step on a team's own past approvals

## License

MIT, see LICENSE.
