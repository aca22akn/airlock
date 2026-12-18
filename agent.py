import os, subprocess
from pathlib import Path
from dotenv import load_dotenv
import ollama
from google import genai
from google.genai import types
import audit
from redaction import scrub

load_dotenv()
MODEL = "gemma4:12b"
ROOT = Path(".").resolve()

gemini_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def read_file(path: str) -> str:
    """Read a source file's contents from the local project.

    Args:
        path: Relative path inside the project.
    """
    p = (ROOT / path).resolve()
    if ROOT not in p.parents and p != ROOT:
        return "Error: path escapes project root."
    audit.record("local", {"tool": "read_file", "path": path})
    return p.read_text()[:4000]


def list_dir(path: str = ".") -> str:
    """List files and folders at a relative path in the project."""
    p = (ROOT / path).resolve()
    audit.record("local", {"tool": "list_dir", "path": path})
    return "\n".join(sorted(x.name for x in p.iterdir()))


def grep(pattern: str, path: str = ".") -> str:
    """Search for a text pattern across files under a relative path."""
    audit.record("local", {"tool": "grep", "pattern": pattern, "path": path})
    result = subprocess.run(
        ["grep", "-rn", pattern, str(ROOT / path)],
        capture_output=True, text=True, timeout=5,
    )
    return result.stdout[:4000] or "No matches."


def gemma_redact(question: str) -> str:
    """Rewrite a question to strip file paths, identifiers, and business logic
    before it's allowed to leave the machine. Runs locally on Gemma."""
    resp = ollama.chat(model=MODEL, messages=[
        {"role": "system", "content": (
            "Rewrite the user's question so it contains no file paths, "
            "variable, function, or class names, company or product names, "
            "or business logic. Keep only the general technical concept. "
            "Reply with the rewritten question only, nothing else."
        )},
        {"role": "user", "content": question},
    ])
    if not (resp.message.content or "").strip():
        raise ValueError("empty rewrite")
    return resp.message.content


def redact(question: str) -> str:
    """Regex scrub, Gemma rewrite, then scrub again in case Gemma wrote
    something that looks like a path or secret. Raises if Gemma is unavailable."""
    return scrub(gemma_redact(scrub(question)))


def ask_gemini(question: str) -> str:
    """Escalate a general technical question to Gemini, with live web
    grounding, when local knowledge genuinely isn't enough. Always sends
    a redacted version, never the raw question."""
    try:
        safe_question = redact(question)
    except Exception as e:
        audit.record("error", {"error": f"escalation blocked, redaction failed: {e}"})
        return "Escalation blocked: local redaction failed, so nothing was sent to Gemini."
    print(f"\u2601\ufe0f  OUTBOUND -> Gemini: {safe_question}")
    audit.record("outbound", {"question": safe_question})

    try:
        resp = gemini_client.models.generate_content(
            model="gemini-3.7-flash",
            contents=safe_question,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())]
            ),
        )
        grounding = resp.candidates[0].grounding_metadata
        sources = [c.web.uri for c in (grounding.grounding_chunks or [])] if grounding else []
        audit.record("inbound", {"answer": resp.text, "sources": sources})
        return resp.text
    except Exception as e:
        print(f"\u26a0\ufe0f  Grounded call failed ({e}), retrying without search")
        try:
            resp = gemini_client.models.generate_content(
                model="gemini-3.7-flash", contents=safe_question,
            )
            audit.record("inbound", {"answer": resp.text, "sources": [], "note": f"grounding failed: {e}"})
            return resp.text
        except Exception as e2:
            audit.record("error", {"error": str(e2)})
            return f"Gemini escalation failed: {e2}"


TOOLS = [read_file, list_dir, grep, ask_gemini]
TOOLS_BY_NAME = {t.__name__: t for t in TOOLS}


def run_agent(user_task: str) -> str:
    messages = [
        {"role": "system", "content": (
            "You are a coding assistant with two kinds of tools: local project "
            "tools (read_file, list_dir, grep) and one cloud escalation tool "
            "(ask_gemini). Use local tools for anything about this project's "
            "own files. You MUST call ask_gemini, rather than answering from "
            "memory, for any general technical knowledge, current events, or "
            "anything you are not fully certain about."
        )},
        {"role": "user", "content": user_task},
    ]
    while True:
        resp = ollama.chat(model=MODEL, messages=messages, tools=TOOLS)
        messages.append(resp.message)
        if not resp.message.tool_calls:
            audit.record("final_answer", {"task": user_task, "answer": resp.message.content})
            return resp.message.content
        for call in resp.message.tool_calls:
            fn = TOOLS_BY_NAME[call.function.name]
            if fn is not ask_gemini:
                print(f"\U0001f512 LOCAL: {call.function.name}({call.function.arguments})")
            result = fn(**call.function.arguments)
            messages.append({"role": "tool", "content": str(result)})


if __name__ == "__main__":
    result = run_agent("list the files in this project")
    print("\nFINAL ANSWER:\n", result)