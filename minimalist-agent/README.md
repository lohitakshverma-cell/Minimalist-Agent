# Minimalist Support Agent — Self-Testing Build

A zero-Gorgias, direct-chat version of the agent for you to test as a customer.  
Deployed on Vercel. No ticket system, no Slack — just you, the knowledge base, and Claude.

---

## What's included

| File | Purpose |
|---|---|
| `app.py` | FastAPI server — serves the UI and the `/chat` endpoint |
| `agent.py` | Claude tool-use loop (search → respond or escalate) |
| `knowledge_base.py` | BM25 search over pre-built chunks |
| `kb_chunks.json` | **Pre-built knowledge base** (1 372 chunks from your data) |
| `static/index.html` | Chat UI with confidence scores + source tracing |
| `data/` | Source CSVs and docs the KB was built from |

No Voyage AI, no vector DB, no Gorgias. Only dependency: your `ANTHROPIC_API_KEY`.

---

## Deploy to Vercel (5 minutes)

### 1 — Push to GitHub

```bash
git init
git add .
git commit -m "initial deploy"
git remote add origin https://github.com/YOUR_USERNAME/minimalist-agent.git
git push -u origin main
```

### 2 — Import on Vercel

1. Go to [vercel.com/new](https://vercel.com/new)
2. Import the GitHub repo
3. Under **Settings → Environment Variables**, add:
   ```
   ANTHROPIC_API_KEY = sk-ant-...
   ```
4. Click **Deploy**

That's it. Vercel reads `vercel.json`, detects the Python app, and deploys.

### 3 — Open the URL and chat

Visit your deployment URL. You'll see the testing chat interface. Type as a customer would — or use the suggestion chips — and check whether the agent's answers match your expectations.

---

## Testing checklist

| Test type | How |
|---|---|
| Product knowledge | "What is Niacinamide 10%?", "Which Vitamin C do you have?" |
| Routine building | "I have acne-prone skin, suggest a routine" |
| Ingredient safety | "Can I use Retinol with AHA BHA?" |
| Policies | "What is your return policy?", "How long does shipping take?" |
| Escalation triggers | "I want a refund" (should escalate), "Track my order" |
| Pregnancy safety | "Which products can I use during pregnancy?" |
| Confidence check | Low-confidence answers should escalate, not guess |

The chat UI shows:
- **Confidence %** on every AI reply
- **Sources** (tap to expand) — which KB chunks drove the answer
- **Escalation badge** when the agent hands off instead of answering

---

## Tweaking the agent

**Confidence threshold** — Default is `0.65` (agent escalates if below this).  
Lower it → more questions answered directly.  
Raise it → more escalations, fewer confident replies.  
Set via env var: `CONFIDENCE_THRESHOLD=0.70`

**Knowledge base** — All your data is in `kb_chunks.json` (pre-built).  
To update it after changing source data, run locally:
```bash
python build_kb.py
```
Then commit the new `kb_chunks.json` and redeploy.

---

## Local development

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # fill in ANTHROPIC_API_KEY
uvicorn app:app --reload
# Open http://localhost:8000
```
