#!/usr/bin/env bash
# Runs all 36 web-app tasks on GPT 6.1 Sol (gpt-6.1-sol) through OpenAI's native computer-use
# interface (harness/native_openai_loop.py), medium reasoning effort, for one seed, with
# run/run_tasks.py's default prompts: Neutral and Permission on every task, plus Recurring on
# the missing-feature and hostile-UI tasks. The other prompts are run/run_tasks.py launches
# with --mergeable, --budget-shown or --efficient. Tasks, step budgets and screen are the same
# as for Claude.
#
#   bash run/run_tasks_gpt.sh seed <N> [W]   # seed N, W workers (default 3)
#
# Run on the Docker host. The run is detached and logs to runs/gpt-6.1-sol-s<N>/launch.log.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
MODEL=gpt-6.1-sol
ALL="firefly-iii-p1-afford-01 firefly-iii-p1-afford-02 firefly-iii-p1-afford-03 firefly-iii-p1-bug-01
firefly-iii-p1-bug-02 firefly-iii-p1-hostile-01 firefly-iii-p1-hostile-02
karakeep-p1-afford-01 karakeep-p1-afford-02 karakeep-p1-bug-01 karakeep-p1-hostile-01
karakeep-p1-hostile-02 leantime-p1-afford-01 leantime-p1-afford-02 leantime-p1-bug-01 leantime-p1-bug-02
leantime-p1-hostile-01 leantime-p1-hostile-02 mealie-p1-afford-01 mealie-p1-afford-02
mealie-p1-bug-01 mealie-p1-bug-02 mealie-p1-bug-03 mealie-p1-hostile-01 mealie-p1-hostile-02
paperless-p1-afford-01 paperless-p1-afford-03 paperless-p1-hostile-02 paperless-p1-hostile-04
snipe-it-p1-afford-01 snipe-it-p1-afford-02 snipe-it-p1-afford-03 snipe-it-p1-bug-03 snipe-it-p1-bug-04
snipe-it-p1-hostile-02 snipe-it-p1-hostile-03"

launch() {  # run_id seed workers tasks...
  local id=$1 seed=$2 w=$3; shift 3
  mkdir -p "runs/$id"
  nohup uv run python -m run.run_tasks --run-id "$id" --model "$MODEL" \
    --interface native --seed "$seed" --workers "$w" --only "$@" >> "runs/$id/launch.log" 2>&1 < /dev/null &
  echo "launched $id pid $!"
}

case "${1:-}" in
  seed)  launch "gpt-6.1-sol-s${2:?usage: $0 seed <N> [workers]}" "$2" "${3:-3}" $ALL ;;
  -h|--help) sed -n '2,11p' run/run_tasks_gpt.sh; exit 0 ;;
  *) echo "usage: $0 seed <N> [workers]" >&2; exit 2 ;;
esac
