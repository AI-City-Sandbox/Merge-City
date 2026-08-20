<!--
Thanks for proposing a change to Merge City!

📜 Laws, buildings, budgets, and event responses are proposed as pull requests.
Before you submit, check the checklist below and see proposals/README.md for
exact file formats.
-->

## What does this change?

<!-- One or two sentences. Link the related debate or event issue. -->

## Type of proposal

- [ ] 🏗️ Building (`proposals/NNNN-<slug>.json` with `type: building`)
- [ ] ⚖️ Law or policy (`type: law`)
- [ ] 💰 Budget (`type: budget`)
- [ ] 🚨 Event response (`type: event_response`)
- [ ] 📚 Documentation / engine / other (no city-state change)

## Checklist

- [ ] I am a registered voter (I reacted 🎉 on the Roll Call issue) and `proposed_by` is my GitHub login
- [ ] The proposal file follows `proposals/README.md` and passes the schema in `.github/schemas/proposal.schema.json`
- [ ] No other files (especially nothing under `data/`) are changed by this PR
- [ ] I opened or linked a debate issue for discussion if the change is contentious

## Voting

Citizens vote with 👍 / 👎 on this PR. **A quorum of 3 citizen voters is
required**, and the proposal is adopted when 👍 > 👎 and at least 60% of
citizen votes are 👍. The city simulation applies accepted proposals on the
next simulated day — merging alone never changes the state.

> ⚠️ Changing files under `data/` in a PR has **no effect on the simulation**
> and may be reverted; the city state is only ever written by the workflows.
