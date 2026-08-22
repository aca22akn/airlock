from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from agent import run_agent
import audit

app = FastAPI()

@app.post("/task")
def task(payload: dict):
    try:
        return {"answer": run_agent(payload["task"]), "log": audit.recent(50)}
    except Exception as e:
        return {"answer": f"Error: {e}", "log": audit.recent(50)}

@app.get("/log")
def log():
    return JSONResponse(audit.recent(50))

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <body style="font-family:monospace;background:#111;color:#eee;padding:20px">
    <h2>Airlock — trust log</h2>
    <div style="margin-bottom:16px">
      <input id="taskInput" placeholder="Ask the agent something..." style="width:420px;padding:6px" />
      <button onclick="sendTask()">Run</button>
      <span id="status"></span>
    </div>
    <div id="answer" style="margin-bottom:16px;color:#fff"></div>
    <div id="log"></div>
    <script>
    async function sendTask() {
      const input = document.getElementById('taskInput');
      document.getElementById('status').innerText = ' running...';
      const res = await fetch('/task', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({task: input.value})
      });
      const data = await res.json();
      document.getElementById('answer').innerText = 'Answer: ' + data.answer;
      document.getElementById('status').innerText = '';
    }
    setInterval(async () => {
      const log = await (await fetch('/log')).json();
      document.getElementById('log').innerHTML = log.map(e => {
        const tag = e.type === 'outbound' ? '☁️ OUTBOUND'
                  : e.type === 'inbound'  ? '📥 RESPONSE'
                  : '🔒 LOCAL';
        const color = e.type === 'outbound' ? '#5cf' : e.type === 'inbound' ? '#fc5' : '#8f8';
        return `<div style="color:${color}">${tag} — ${JSON.stringify(e)}</div>`;
      }).join('');
    }, 1000);
    </script></body>"""