# Six-week AI agent pilot: checklist

1. **Baseline.** Measure the eight metrics on the current process for 2–4 weeks.
2. **Pair tasks.** Pair backlog items by type (bug, feature, refactor) and size estimate.
3. **Split at random.** Within each pair, a coin decides which side gets which task. People don't choose.
4. **Same gates.** Same review rules, same definition of "accepted", same return-reason labels on both sides.
5. **Freeze tooling.** No model or prompt changes mid-pilot, or log each change with its date.
6. **Size.** Six weeks, 30+ tasks per side. Report medians, 85th percentiles and ranges.
7. **Instability.** Track defect escape and change failure rate during the pilot and for 30 days after.
8. **Decision rule, written before the start.** Example: adopt if cost per accepted task drops by 20% or more with no rise in defect escape.

Traps: seasonality, task mix, the novelty effect, tool changes mid-pilot, people choosing which tasks go to agents.
