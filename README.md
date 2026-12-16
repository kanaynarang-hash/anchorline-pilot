# Anchorline Capital: news-driven paper-trading pilot

Autonomous system on an Alpaca **paper** account ($100,000 pretend money). No real money is connected.

- Dashboard: https://anchorline-pilot-dun.vercel.app/karthik (full), `/family` (one family's share), `/anand` (summary)
- Every 5 minutes a GitHub Action calls `/api/tick`. A tick reads Karthik's emails, settles orders, exits positions (stop loss, take profit, or a day before the 3-trading-day limit), screens new Alpaca/Benzinga news with an LLM, and buys only for a specific news event. Each trade stores its reason and the news link.
- Rules are enforced in code, not by the LLM (`logic.py`): max 10% per stock, cash reserve, no margin, bounded email-driven changes. Emails are accepted only from squad_1@pg27.mesaschool.co and only if the receiving server verifies the school domain.
- Source trust: each (source, event type) starts at 0.50 and moves with the return of each closed trade; low trust lowers a source's effective confidence.
- Daily report email at 18:00 IST, including quiet days.
- Data lives in Neon Postgres. Secrets are environment variables only.
- Tests: `python3 -c "import sys; sys.path.insert(0,'tests'); import test_logic as t; [getattr(t,n)() for n in dir(t) if n.startswith('test_')]"`

Not investment advice.
