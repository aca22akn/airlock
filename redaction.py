"""Deterministic scrubbing for anything with a recognisable shape.

Runs before and after the Gemma rewrite in agent.redact(). It knows nothing
about meaning: client names, function names and business rules pass through.
When a match is ambiguous it redacts, because a vaguer question is cheaper
than a leak.
"""
import ipaddress
import re

_Q = "\"'`"
_SEG = rf"[^\\/\s{_Q}<>|:*?]+(?: [^\\/\s{_Q}<>|:*?]+){{0,3}}"  # a folder name, spaces allowed
_SECRET_NAME = (
    r"(?:password|passwd|pwd|passphrase|_pass\b|secret|token(?!s|iz)|credential"
    r"|api[_-]?key|access[_-]?key|private[_-]?key)"
)
_VALUE = rf"(?P<q>[{_Q}])(?:(?!(?P=q))[^\n])+|[^\s{_Q}]+"
_NOT_A_SECRET = rf"(?!\\?[{_Q}]?\[SECRET\]|(?:None|null|true|false|str|string|bytes)\b|os\.|process\.env)"


def _ip(match):
    try:
        ip = ipaddress.ip_address(match[0])
    except ValueError:
        return match[0]
    # 127.0.0.1, 0.0.0.0 and ::1 are the same on every machine.
    return match[0] if ip.is_loopback or ip.is_unspecified else "[IP]"


# Order matters: whole URLs and key=value pairs go before the parts inside them.
PATTERNS = [(re.compile(p), r) for p, r in [
    (r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", "[SECRET]"),
    (r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b", "[SECRET]"),                    # AWS
    (r"\b(?:gh[pousr]_|github_pat_)\w{20,}", "[SECRET]"),              # GitHub
    (r"\bsk-[\w-]{20,}", "[SECRET]"),                                  # OpenAI, Anthropic
    (r"\b(?:AIza[\w-]{30,}|ya29\.[\w-]{20,})", "[SECRET]"),            # Google
    (r"\bxox[a-z]-[\w-]{10,}|\bhooks\.slack\.com/services/\S+", "[SECRET]"),
    (r"\b(?:[srp]k_(?:live|test)|whsec)_\w{10,}", "[SECRET]"),         # Stripe
    (r"\beyJ[\w-]+\.[\w-]+(?:\.[\w-]*)?", "[SECRET]"),                 # JWT
    (r"(?i)\b(bearer|basic)\s+(?=\S*\d)[\w.~+/=-]{8,}", r"\1 [SECRET]"),
    # URLs with credentials, then URLs on internal or single-label hosts
    (rf"\b[A-Za-z][\w+.-]*://[^\s/{_Q}<>]+@[^\s{_Q}<>]+", "[URL]"),
    (r"\bgit@[\w.-]+:[\w./~-]+", "[URL]"),
    (rf"(?i)\b(?!file:)[a-z][\w+.-]*://(?!localhost\b)(?:[\w.-]+\.(?:internal|corp|lan|local|intranet)"
     rf"|[\w-]+|(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.[\d.]+)(?=[:/?#\s{_Q}<>),]|\.?$|\.\s)[^\s{_Q}<>]*", "[URL]"),
    (rf"(?i)((?<![\w-])[\w-]*{_SECRET_NAME}[\w-]*\\?[{_Q}]?\s*(?:=>|[:=])\s*\\?){_NOT_A_SECRET}(?:{_VALUE})",
     r"\1\g<q>[SECRET]"),
    (rf"(?i)(--[\w-]*{_SECRET_NAME}[\w-]*\s+)(?:{_VALUE})", r"\1[SECRET]"),
    (r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}", "[EMAIL]"),
    # Quoted paths may contain spaces anywhere; unquoted ones only inside folder names
    (rf"([{_Q}])(?:[A-Za-z]:[\\/]|\\\\|~/|/[^/{_Q}\n]+/)[^{_Q}\n]*\1", r"\1[PATH]\1"),
    (rf"(?:\b[A-Za-z]:|%\w+%|(?<![\w\\])\\{{1,3}}\\[\w.$-]+)[\\/]+(?:{_SEG}[\\/]+)*[^\s{_Q}<>|:*?]*", "[PATH]"),
    (rf"file://[^\s{_Q}<>]+", "[PATH]"),
    (rf"(?<![\w/.~])(?:~[\w-]*|\$\w+|\$\{{\w+\}}|\.{{1,2}})?/[^\s/{_Q}<>:,()]+/(?:\\ |[^\s{_Q}<>:,()])+", "[PATH]"),
    (rf"(?<![\w/.~])(?:~|\$\w+)/(?:\\ |[^\s{_Q}<>:,()])+", "[PATH]"),
    # Relative paths need a file extension, so "client/server" and "and/or" survive
    (r"(?<![\w/\\.@-])(?:\.{1,2}[\\/])?(?:[\w-]+[\\/])+[\w.-]*\.[A-Za-z]\w{0,9}\b", "[PATH]"),
    (r"(?i)\b[\w-]+(?:\.[\w-]+)*\.(?:internal|corp|lan|intranet)\b(?!\.\w)", "[HOST]"),
    (r"(?<![\w.:])(?:\d{1,3}(?:\.\d{1,3}){3}|(?=[A-Fa-f:]*\d)[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7})(?!\w)", _ip),
]]


def scrub(text: str) -> str:
    """Replace every recognisable path, secret, email, IP and internal URL."""
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text
