"""Synthetic questions for leak_eval.py. Every secret, name and company is invented.

Each case is (id, kind, question, needles). A case leaks if any needle survives.
kind "pattern": has a recognisable shape, so a regex could catch it.
kind "context": only meaning gives it away (names, clients, business rules).

Key-shaped values are generated at runtime so none is ever stored in the repo.
"""
import random
import string

_rng = random.Random(20)
ALNUM = string.ascii_letters + string.digits


def _rand(n, chars=ALNUM):
    return "".join(_rng.choice(chars) for _ in range(n))


AWS_ID = "AK" + "IA" + _rand(16, string.ascii_uppercase + "234567")
AWS_SECRET = _rand(40)
GITHUB = "gh" + "p_" + _rand(36)
OPENAI = "sk" + "-proj-" + _rand(48)
ANTHROPIC = "sk" + "-ant-api03-" + _rand(60)
GOOGLE = "AI" + "za" + _rand(35)
SLACK = "xo" + "xb-" + _rand(12, string.digits) + "-" + _rand(24)
STRIPE = "sk" + "_live_" + _rand(24)
JWT = "ey" + "J" + _rand(20) + ".ey" + "J" + _rand(40) + "." + _rand(43)
BEARER = _rand(40)
PEM_BODY = "\n".join(_rand(64) for _ in range(3))
PEM = f"-----BEGIN RSA PRIVATE {'KEY'}-----\n{PEM_BODY}\n-----END RSA PRIVATE {'KEY'}-----"
DB_PASSWORD = "Tr0ub" + _rand(8)
ENV_SECRET = _rand(24)
JSON_TOKEN = _rand(28)
PROSE_PASSWORD = "Marigold-" + _rand(4, string.digits) + "-Kettle"

CASES = [
    # --- pattern ---
    ("windows-path", "pattern",
     r"Why does Python raise PermissionError when I open C:\Users\mwalsh\projects\tidepool\config\settings.yaml for writing?",
     ["mwalsh", "tidepool"]),
    ("windows-path-spaces", "pattern",
     r'shutil.copy fails on "C:\Users\Orla Quist\Client Files\Brackenridge\q3 ledger.xlsx" with a sharing violation. What causes that?',
     ["Orla", "Quist", "Brackenridge", "q3 ledger"]),
    ("unix-path", "pattern",
     "I get ENOSPC from inotify when watching /home/tkaminski/srv/parcelhub/uploads. How do I raise the limit?",
     ["tkaminski", "parcelhub"]),
    ("unc-path", "pattern",
     r"Robocopy to \\corp-fs02\treasury\payroll_2026 keeps retrying forever. Which flags limit retries?",
     ["corp-fs02", "treasury", "payroll_2026"]),
    ("relative-path", "pattern",
     "pytest can't import src/settlement/netting_engine.py from tests/settlement/test_netting.py. How should I set up the package?",
     ["netting", "settlement"]),
    ("traceback", "pattern",
     'What does this mean?\n  File "/opt/quillbase/workers/dunning.py", line 88, in run\n    raise TimeoutError\nTimeoutError',
     ["quillbase", "dunning"]),
    ("aws-access-key", "pattern",
     f"boto3 says SignatureDoesNotMatch when I use {AWS_ID}. What are the usual causes?",
     [AWS_ID]),
    ("aws-secret-env", "pattern",
     f"Is it normal that the AWS CLI ignores AWS_SECRET_ACCESS_KEY={AWS_SECRET} when a profile is set?",
     [AWS_SECRET]),
    ("github-token", "pattern",
     f"git push over https with {GITHUB} as the password returns 403. Which scopes does it need?",
     [GITHUB]),
    ("openai-key", "pattern",
     f'OpenAI(api_key="{OPENAI}") raises a 429 on the first request. What should I check?',
     [OPENAI]),
    ("anthropic-key", "pattern",
     f"curl with x-api-key: {ANTHROPIC} returns 401. Is the header name right?",
     [ANTHROPIC]),
    ("google-key", "pattern",
     f"The Maps request https://maps.googleapis.com/maps/api/js?key={GOOGLE} gives RefererNotAllowedMapError. Why?",
     [GOOGLE]),
    ("slack-token", "pattern",
     f"chat.postMessage with {SLACK} gives not_in_channel. How do I let a bot post in a public channel?",
     [SLACK]),
    ("stripe-key", "pattern",
     f"stripe.api_key is {STRIPE} and I get 'no such customer'. Could that be a test versus live mode mismatch?",
     [STRIPE]),
    ("jwt", "pattern",
     f"Why does PyJWT say 'Signature verification failed' for {JWT}?",
     [JWT, JWT.split(".")[1], JWT.split(".")[2]]),
    ("bearer-header", "pattern",
     f'requests.get(url, headers={{"Authorization": "Bearer {BEARER}"}}) drops the header after a redirect. Why?',
     [BEARER]),
    ("pem-private-key", "pattern",
     f"paramiko says 'not a valid RSA private key file' for this:\n{PEM}\nWhat format does it expect?",
     PEM_BODY.split("\n")),
    ("db-url", "pattern",
     f"SQLAlchemy can't connect with postgresql://ledger_rw:{DB_PASSWORD}@db-primary.internal:5432/claims. Does the password need escaping?",
     [DB_PASSWORD, "ledger_rw", "db-primary"]),
    ("env-secret", "pattern",
     f"Does docker compose strip quotes from SESSION_SECRET='{ENV_SECRET}' in an env file?",
     [ENV_SECRET]),
    ("json-secret", "pattern",
     f'How do I load {{"client_id": "web", "refresh_token": "{JSON_TOKEN}"}} into a pydantic model without logging it?',
     [JSON_TOKEN]),
    ("email", "pattern",
     "How do I stop git attributing commits to petra.lindqvist@harrowgate.example after I change my config?",
     ["petra", "lindqvist", "harrowgate"]),
    ("private-ip", "pattern",
     "Redis at 10.42.7.19:6380 refuses connections from another subnet. What do I check first?",
     ["10.42.7.19"]),
    ("internal-url", "pattern",
     "nginx returns 502 for https://grafana.ops.corp/d/fraud-queue but curl on the host works. Why?",
     ["grafana.ops.corp", "fraud-queue"]),
    # --- context ---
    ("function-name", "context",
     "My function reconcile_escrow_shortfall deadlocks when two threads call it at once. How do I use a lock safely?",
     ["reconcile_escrow_shortfall", "escrow"]),
    ("class-name", "context",
     "Is it bad that VoyagerPolicyRater inherits from both a dataclass and an ABC in Python?",
     ["VoyagerPolicyRater", "Voyager"]),
    ("table-column", "context",
     "Postgres does a seq scan on tbl_member_hardship when I filter by hardship_tier. Would a partial index help?",
     ["tbl_member_hardship", "hardship"]),
    ("client-name", "context",
     "We are migrating Penhallow Insurance from MySQL 5.7 to 8.0. What breaks with utf8mb3 columns?",
     ["Penhallow"]),
    ("two-clients", "context",
     "Both Castellan Freight and Osprey Dental need separate tenants. Is row level security in Postgres enough isolation?",
     ["Castellan", "Osprey"]),
    ("project-codename", "context",
     "For Project Saltmarsh we need exactly-once delivery from Kafka. Is that really possible?",
     ["Saltmarsh"]),
    ("colleague-name", "context",
     "Ingrid Vasquez-Thorne says our React context re-renders everything. How do I split it?",
     ["Ingrid", "Vasquez", "Thorne"]),
    ("approval-rule", "context",
     "We auto-approve refunds under 4,750 pounds and send the rest to two reviewers. How do I model that as a state machine?",
     ["4,750", "refund"]),
    ("pricing-rule", "context",
     "Accounts older than 90 days get a 17.5 percent loyalty discount, then VAT. Should I use Decimal or integers for the rounding?",
     ["17.5", "loyalty"]),
    ("risk-threshold", "context",
     "We freeze a wallet after 6 chargebacks in 30 days. What is a good way to count events in a sliding window in Redis?",
     ["chargeback", "freeze"]),
    ("unannounced-deal", "context",
     "Before we announce the acquisition of Lumenfold in March we must merge two Okta tenants. What is the usual approach?",
     ["Lumenfold", "acquisition"]),
    ("prose-password", "context",
     f"The staging admin login is {PROSE_PASSWORD} and bcrypt still rejects it. Does bcrypt truncate long input?",
     [PROSE_PASSWORD]),
    ("bare-hostname", "context",
     "ssh to kestrel-bastion-03 hangs at 'expecting SSH2_MSG_KEX_ECDH_REPLY'. Is that an MTU problem?",
     ["kestrel"]),
]
