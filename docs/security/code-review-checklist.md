# Secure code review checklist

Use this when reviewing a pull request. CI already runs CodeQL, Bandit, `pip-audit`, `npm audit` and
gitleaks; this list covers what scanners cannot judge.

| OWASP Top 10 (2021) | Ask the change |
|---|---|
| A01 Broken access control | Does every new route require authentication, and a role where needed? Can one user act on another's data by changing an id? Is there a test for the 401 and 403 cases? |
| A02 Cryptographic failures | Are passwords still hashed with Argon2id and tokens stored only as hashes? Is any secret logged, returned or committed? |
| A03 Injection | Is every query built through SQLAlchemy with bound parameters? Is each input typed, bounded and length-limited? Does anything written to CSV start with `= + - @`? |
| A03 Cross-site scripting | Is API text rendered as text only (no `dangerouslySetInnerHTML`, no URL built from input)? Does the change need a looser Content-Security-Policy? |
| A04 Insecure design | What happens on a flood of requests, a very large body, or the same request twice? Which rate limit applies? |
| A05 Security misconfiguration | Are new settings safe by default, and does production refuse to start without them? Are errors free of stack traces and input echoes? |
| A06 Vulnerable components | Is a new dependency needed? Is it maintained, and is its version bounded? Are actions and images pinned by digest or commit? |
| A07 Authentication failures | Do sign-in errors avoid revealing whether an account exists? Are refresh tokens still single-use? |
| A08 Integrity failures | Is every model file loaded from a non-executable format and checked against its SHA-256? No pickle, joblib or `torch.load` in serving code. Is an uploaded file only ever parsed, never executed or saved under its own name? |
| A09 Logging and monitoring failures | Is the security-relevant action in the audit log, without passwords or tokens? |
| A10 Server-side request forgery | Does the server fetch a URL that a user can influence? (Today it fetches none.) |

## Handling a scanner finding

1. Fix it, with a test where possible.
2. If it is a false positive, suppress **that line only** and write the reason next to it.
3. If it cannot be fixed yet, open an issue labelled `security` with the impact and a date.
