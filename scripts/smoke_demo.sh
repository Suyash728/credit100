#!/usr/bin/env bash
# Deterministic demo-path check. Usage: API=http://localhost:8787 bash scripts/smoke_demo.sh [--privacy]
set -euo pipefail
API="${API:-http://localhost:8787}"
PRIV=false; [[ "${1:-}" == "--privacy" ]] && PRIV=true
echo "== health";  curl -fsS "$API/health"; echo
echo "== samples"; SAMPLE_ID=$(curl -fsS "$API/api/samples" | jq -r '.data[0].id'); echo "$SAMPLE_ID"
echo "== start run (privacy_mode=$PRIV)"
RID=$(curl -fsS -X POST "$API/api/runs" -H 'content-type: application/json' \
  -d "$(jq -n --arg s "$SAMPLE_ID" --argjson p "$PRIV" '{sample_id:$s, privacy_mode:$p}')" | jq -r .data.run_id)
echo "run_id=$RID"
for _ in $(seq 1 120); do
  S=$(curl -fsS "$API/api/runs/$RID" | jq -r '[.data.events[].status] | last')
  [[ "$S" == "interrupted" || "$S" == "error" ]] && break; sleep 1
done
curl -fsS "$API/api/runs/$RID" | jq -c '.data.events[] | {node,status,tier_used,ms,error}'
[[ "$S" == "interrupted" ]] || { echo "FAIL: graph did not reach human_loss_gate"; exit 1; }
echo "== resume with consequential loss"
curl -fsS -X POST "$API/api/runs/$RID/resume" -H 'content-type: application/json' \
  -d '{"approve":true,"consequential_loss_inr":125000,"loss_note":"Home loan delayed"}'
echo
for _ in $(seq 1 30); do
  R=$(curl -fsS "$API/api/runs/$RID" | jq -r '.data.state.result // empty'); [[ -n "$R" ]] && break; sleep 1
done
echo "result=$R"
curl -fsS "$API/api/runs/$RID/export?format=md" | head -n 10
[[ "$R" == "rbios_dossier_ready" ]] && echo "SMOKE PASS" || { echo "SMOKE FAIL"; exit 1; }
