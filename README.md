# Credit100

Autonomous statutory credit dispute auditor for Indian borrowers. Compares credit-report tradelines (CIBIL, Experian, CRIF High Mark, Equifax) against bank NOCs, tracks RBI's 30-day resolution clock, computes ₹100/calendar-day delay compensation deterministically, checks CIC Internal Ombudsman compliance, and drafts RB-IOS 2026 CMS complaints.

## Architecture

- **Backend (`backend/`)**: FastAPI + LangGraph stateful enforcement agent + `pdfplumber` PDF extraction + deterministic Python statutory ledger (`₹100/day` calculation, zero LLM arithmetic) + PII masking & 3-tier LLM router (Groq, Gemini, optional local vLLM via `PRIVACY_MODE=1`).
- **Frontend (`frontend/`)**: Next.js 16 (React 19, Tailwind CSS, shadcn/ui) desktop studio with PDF upload, forensic tradeline-vs-NOC diff canvas, statutory penalty ticker, live SSE execution trace, human-in-the-loop consequential-loss confirmation, and Markdown/CMS dossier export.

## Local Quickstart

1. Copy `.env.example` to `.env` and set your API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`) or run with `LLM_MOCK=1`.
2. Install dependencies:
   ```bash
   cd backend && uv sync
   cd ../frontend && npm install
   ```
3. Run the local servers:
   ```bash
   bash scripts/dev.sh
   ```
4. Run full local checks:
   ```bash
   bash scripts/ci-local.sh
   ```

## Environment Variables

- `GROQ_API_KEY` — Tier 1 cloud inference key
- `GEMINI_API_KEY` — Tier 2 cloud inference key
- `VLLM_BASE_URL` — Local OpenAI-compatible vLLM endpoint (default `http://127.0.0.1:8001/v1`)
- `VLLM_MODEL` — Local model identifier (default `nvidia/Qwen3-14B-NVFP4`)
- `PRIVACY_MODE` — Set `1` to route all LLM calls to the local vLLM tier only
- `CORS_ORIGINS` — Allowed frontend origins (default `http://localhost:3000`)
- `NEXT_PUBLIC_API_URL` — Backend API base URL (default `http://localhost:8787`)
- `LLM_MOCK` — Set `1` for deterministic offline test/demo replies

## Quality Evidence

- `bash scripts/ci-local.sh` passed on Python 3.12 and Next.js 16.5.3. Pytest passed **75 tests** with **93.31%** backend line coverage against the **75%** minimum. Ruff, Bandit and Gitleaks passed.
- ESLint, Prettier, TypeScript and the production build passed. Vitest passed **17 tests** with **61.07%** frontend line coverage. Playwright passed **3** browser scenarios with **0 serious or critical** axe WCAG 2.2 AA findings across 10 scans.
- `npm audit` reported zero vulnerabilities. `pip-audit` reported zero findings with the existing [Pillow ImageMath advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) exception. Credit100 does not use ImageMath.
- Lighthouse on a fresh production build scored **100 Performance**, **100 Accessibility** and **96 Best Practices**.
- Both smoke commands completed with `rbios_dossier_ready`. Live vLLM extraction and drafting passed for all three sample cases and a multipart PDF pair. The default routing run also completed through vLLM fallback. Live Groq and Gemini verification requires provider credentials.

## License

MIT — see [LICENSE](LICENSE).
