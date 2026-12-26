# Threat model

## What is protected

| Asset | Harm if lost |
|---|---|
| The to-do list and its notes | A warning is closed or deleted, and a machine fails |
| Accounts, sessions and API keys | An attacker reads or changes another person's records |
| Uploaded logs and recordings | Production data leaks |
| Model files | Results are manipulated, or loading a file runs code |
| Availability | Checks cannot be run |

## Trust boundaries

```mermaid
flowchart LR
    internet([Internet]) ==>|untrusted| proxy[proxy]
    subgraph private[private network]
        proxy --> api[API]
        api --> data[(database, cache)]
    end
    registry([build pipeline]) ==>|images and models| api
```

The database and cache are on an internal network. The API publishes no port; only the proxy does.

## Threats and defences

| Threat | Defence | Test |
|---|---|---|
| SQL injection | SQLAlchemy bound parameters only; typed, bounded input | `test_sql_injection_in_login` |
| Cross-site scripting | React renders text only; strict Content-Security-Policy | `test_security_headers`, `test_pages_and_deep_links_come_with_the_page_policy` |
| Cross-site request forgery | Bearer tokens; the refresh cookie is `SameSite=Strict` and needs a custom header | `test_refresh_needs_the_csrf_header`, `test_refresh_cookie_flags` |
| Spreadsheet formula injection | Risky cells are prefixed on export | `test_a_spreadsheet_cannot_be_made_to_run_an_asset_name` |
| Forged or altered tokens | Fixed algorithm, issuer, audience and expiry checked | `test_forged_tokens_are_rejected` |
| Stolen refresh token | Single use, stored hashed; reuse ends every session | `test_reusing_a_refresh_token_ends_every_session` |
| Password guessing | Argon2id; limits per address; identical errors | `test_login_is_rate_limited`, `test_unknown_user_and_wrong_password_look_the_same` |
| Stolen password | Optional authenticator code (TOTP), each used once; secret encrypted at rest | `test_sign_in_asks_for_a_code_and_takes_each_once`, `test_the_secret_is_encrypted_at_rest_and_the_demo_cannot_use_it` |
| Leaked API key | Can only run checks; stored as a keyed hash; deletable at once | `test_a_key_is_shown_once_and_cannot_manage_the_account` |
| Reading another account's records | Every query is filtered by owner on the server | `test_each_account_sees_and_changes_only_its_own_checks` |
| Privilege escalation | Role checked on the server; unknown fields refused | `test_analyst_cannot_use_admin_routes`, `test_mass_assignment_is_rejected` |
| Floods and huge requests | Proxy and per-user limits; 12 MB body cap; row and engine caps | `test_oversized_bodies_are_refused`, `test_sign_ups_are_rate_limited` |
| A pasted report crafted to stall the server | Read line by line with a length cap, no backtracking patterns | `test_a_crafted_paste_is_answered_at_once` |
| A malicious file upload | Files are parsed as numbers or text, never executed or written to disk by name | `test_a_log_that_cannot_be_used_is_explained`, `test_what_cannot_be_judged_is_explained` |
| Tampered model file | Text and ONNX formats only, SHA-256 verified, no upload route | `test_a_changed_model_file_is_refused` |
| Path traversal | Static files are served only from inside the web folder | `test_nothing_outside_the_web_folder_or_internal_is_served` |
| Information leaks | Errors never repeat the input or show a stack trace; `/metrics` private; docs off in production | `test_validation_problems_are_sentences_that_never_repeat_the_input`, end-to-end checks |
| Server-side request forgery | The server fetches no user-supplied address | code review |
| Vulnerable or malicious dependencies | Audits, CodeQL, Bandit, Trivy, ZAP; actions and images pinned by hash; secret scanning | CI |
| Container escape and lateral movement | Non-root, read-only filesystem, no capabilities, no new privileges | CI container checks |
| Repudiation | Audit log of sign-ins and account changes | `test_security_events_are_audited` |

## Accepted risks and gaps

| Risk | Why accepted | Before real use |
|---|---|---|
| One LightGBM advisory with no fixed release ([#3](https://github.com/GeorgeEkramy/predictive-maintenance-rul/issues/3)) | It needs a crafted model file, and only checksummed own files are loaded | Upgrade when a fix ships |
| The checksum sits beside the model file | Detects corruption and partial tampering, not an attacker who can rewrite both | Sign the files and verify the signature |
| No single sign-on | Out of scope for a reference project | Use the company identity provider |
| An access token stays valid until it expires (15 minutes) | No session lookup on each request | Add a revocation list |
| No independent penetration test | Automated scanning only | Commission one |
