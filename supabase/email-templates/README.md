# Auth email templates

Paste into Supabase Dashboard > Authentication > Emails > Templates. Sign-in and signup show the 8-digit code via `{{ .Token }}`. Change email uses a confirm button, because the app has no code box for email changes.

| Template | Subject | File |
|---|---|---|
| Magic Link (sign-in code) | `Your BetterMe sign-in code` | magic-link-sign-in-code.html |
| Confirm signup | `Welcome to BetterMe: confirm your email` | confirm-signup.html |
| Change Email Address | `Confirm your new BetterMe email` | change-email-address.html (link button, uses {{ .ConfirmationURL }} and {{ .NewEmail }}) |

The logo loads from https://bettermefitness.app/logo.png.
