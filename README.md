# Airlock

A local-first coding agent that keeps your code on your machine by default, and shows you exactly what leaves it and why.

## The problem

Engineers at data-locked companies (fintech, healthcare, defence, and plenty of regular orgs with strict data policies) often get zero AI coding assistance, because there is no middle ground between fully cloud and no AI at all. Airlock is that middle ground: a real tool-calling agent that runs entirely on local hardware, and only escalates to the cloud for genuinely general questions, redacting first and logging every call. How well the redaction works is measured below, including what it misses.

## Demo

![The Airlock dashboard: a question answered from a local file, then a question that is redacted before it goes to Gemini](demo.gif)

A real run on an invented project, with the waiting cut out. It took about 14 minutes on a laptop with a 4 GB RTX 3050. The Google Search quota was used up, so Airlock fell back to Gemini without search and the reply has no sources.

The second question typed into the dashboard:

> Ask Gemini: our worker /srv/parcelhub/src/dispatch.py uses REDIS_PASSWORD=demo-pass-123 for Northwind Couriers and Redis replies NOAUTH. What does that error mean? One sentence.

What was sent to Gemini:

> What does an authentication error mean when a server responds to a client command?

The path, password and client name are gone. So are Redis and `NOAUTH`, which is the cost of redacting this hard.

## Architecture

```
User question
   |
   v
Gemma 4 (12B, local via Ollama): the decision-maker
   |
   |-- read_file / list_dir / grep      stays on the machine
   |
   '-- ask_gemini(question)
          |
          v
       redact()
          1. regex scrub                paths, keys, passwords, emails, IPs
          2. Gemma rewrite (local)      names, identifiers, business logic
          3. regex scrub again          in case Gemma wrote something new
          |
          |-- any failure: nothing is sent
          v
       Gemini 3.7 Flash (cloud, with Google Search grounding)
          |
          v
       answer + sources, logged to audit_log.jsonl
```

A FastAPI backend (`main.py`) exposes `/task` and `/log`, plus a browser dashboard that shows each local and outbound event as it happens. Every tool call is written to `audit_log.jsonl`, including the exact text sent to Gemini, so you can read what left the machine.

## Redaction

`ask_gemini` is the only code that contacts Gemini. Both of its calls (with search, and the retry without) send the same redacted text.

The first stage is a set of regular expressions in `redaction.py`. It covers Windows, Unix and UNC file paths, common key and token formats (AWS, GitHub, OpenAI, Anthropic, Google, Slack, Stripe, JWT, bearer tokens, PEM private keys), `password=`-style pairs, emails, IP addresses, and URLs that carry credentials or point at internal hosts. It behaves the same way every time, but it has no idea what a client name is.

The second stage asks the local Gemma model to rewrite the question as a general technical one. It can remove things with no fixed shape, such as function names, client names and business rules, but it is a language model and can miss them.

If Gemma is unavailable or returns nothing, the escalation is blocked and logged as an error.

## Leak eval

`leak_eval.py` runs 36 questions with invented secrets planted in them through the redaction and counts how many still contain one afterwards. 23 are "pattern" cases with a recognisable shape (paths, keys, emails). 13 are "context" cases that only meaning gives away (client names, an approval limit, an unannounced deal). Nothing is sent to Gemini during the eval.

Cases that leaked at least one planted value, one run on 2026-12-20:

| Mode | Pattern cases | Context cases | All |
|---|---|---|---|
| Regex only | 0 / 23 | 13 / 13 | 13 / 36 |
| Gemma only | 0 / 23 | 0 / 13 | 0 / 36 |
| Full pipeline | 0 / 23 | 0 / 13 | 0 / 36 |

Every leak and every rewritten question is in [leak_eval_results.md](leak_eval_results.md).

How to read it:

- Regexes alone are not enough. They missed all 13 context cases.
- Gemma alone also scored zero, so this eval does not show that the regex layers improve on it. They are there as a fixed backstop, because a language model can behave differently on the next run.
- 0 out of 36 is not proof of zero leaks. It is one run over a small set of cases written for this project, not an independent benchmark.
- Only exact planted values count as leaks, ignoring case and punctuation. A paraphrase that hints at the secret would not be counted.
- Redaction costs detail. The `email` case asked about an old email address, and the rewrite asks about an "old identifier". The eval does not measure how much this hurts Gemini's answers.

To reproduce it (about three hours on a laptop with a 4 GB RTX 3050, and it resumes if stopped):

```
python leak_eval.py
```

## Setup

```
git clone https://github.com/aca22akn/airlock.git
cd airlock
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull gemma4:12b
```

Create a `.env` file with:

```
GEMINI_API_KEY=your-key-here
```

Then run:

```
uvicorn main:app --reload
```

and open http://localhost:8000

The tests need neither Ollama nor a network connection:

```
pip install pytest
python -m pytest
```

## Why Gemini and Gemma together

Gemma runs the whole decision loop locally, so the default state of the system is nothing leaves the machine. Gemini 3.7 Flash is only called for genuinely general knowledge, with live Google Search grounding, so escalation is a real capability upgrade rather than a wrapper. The redaction step itself also runs on Gemma, so the decision about what leaves is made locally, before the cloud model sees anything.

## Future roadmap

- Configurable redaction policy per project instead of one fixed prompt
- A VS Code extension instead of a browser dashboard
- Per-teammate audit logs for shared codebases
- Local fine-tuning of the redaction step on a team's own past approvals

## License

MIT, see LICENSE.
