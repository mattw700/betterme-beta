# Auth email templates

Paste into Supabase Dashboard > Authentication > Emails > Templates. Both show the 8-digit code via `{{ .Token }}` (no link).

| Template | Subject | File |
|---|---|---|
| Magic Link (sign-in code) | `Your BetterMe sign-in code` | magic-link-sign-in-code.html |
| Confirm signup | `Welcome to BetterMe: confirm your email` | confirm-signup.html |

The logo loads from https://bettermefitness.app/logo.png.
