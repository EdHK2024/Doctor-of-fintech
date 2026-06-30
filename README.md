# Doctor-of-fintech

## Daily Global News Email

This repository sends a daily email digest of major global news from the past 24 hours to **Edward.Zhangyuan@gmail.com**.

### What it covers

Headlines are aggregated from:

- BBC World
- The Guardian World
- NY Times World
- Al Jazeera
- NPR World
- DW World

The digest runs automatically every day at **08:00 UTC** via GitHub Actions.

### One-time setup (required)

Email delivery needs credentials stored as GitHub Actions secrets. Add these in your repo under **Settings → Secrets and variables → Actions**.

#### Option A: Resend (recommended)

1. Create a free account at [resend.com](https://resend.com).
2. Verify a sending domain, or use Resend's test sender for initial testing.
3. Create an API key.
4. Add these repository secrets:

| Secret | Value |
|--------|-------|
| `RESEND_API_KEY` | Your Resend API key |
| `DIGEST_FROM` | Sender address, e.g. `Global News <news@yourdomain.com>` |

> Resend's free tier can only send to external addresses after you verify a custom domain.

#### Option B: Gmail SMTP

1. Enable 2FA on your Google account.
2. Create an [App Password](https://myaccount.google.com/apppasswords).
3. Add these repository secrets:

| Secret | Value |
|--------|-------|
| `SMTP_USERNAME` | Your Gmail address |
| `SMTP_PASSWORD` | Gmail app password |
| `DIGEST_FROM` | Same Gmail address |
| `SMTP_HOST` | `smtp.gmail.com` (optional) |
| `SMTP_PORT` | `587` (optional) |
| `SMTP_SECURE` | `false` (optional) |

### Manual test

```bash
# Preview today's digest without sending email
python3 scripts/daily_news_digest.py --dry-run

# Send immediately (requires credentials in environment)
export RESEND_API_KEY=your_key
export DIGEST_FROM="Global News <news@yourdomain.com>"
python3 scripts/daily_news_digest.py
```

You can also trigger a send from GitHub under **Actions → Daily Global News Email → Run workflow**.

### Configuration

| Environment variable | Default | Description |
|---------------------|---------|-------------|
| `DIGEST_TO` | `Edward.Zhangyuan@gmail.com` | Recipient email |
| `DIGEST_FROM` | `onboarding@resend.dev` | Sender email |
| `NEWS_HOURS` | `24` | Lookback window in hours |
| `MAX_ARTICLES` | `20` | Maximum headlines in digest |
