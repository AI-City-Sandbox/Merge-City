# 👥 Citizenship in Merge City

Citizenship is what turns a GitHub account into a player. Citizens propose
and vote; everyone else can read, comment, debate, and open issues.

## Registration

Two equivalent paths:

1. **Registration Issue** — open a
   [Citizen Registration issue](../../issues/new?template=citizen-registration.yml).
2. **Roll Call** — comment `/join` on the
   [Roll Call issue](../../issues?q=label%3Aroll-call).

Both lead to the same place: a maintainer (or community moderator) reviews
the applicant.

## Approval criteria

- The GitHub account must be **at least 7 days old** (anti-spam).
- The applicant must agree to the [Code of Conduct](CODE_OF_CONDUCT.md) and
  the city rules in [GOVERNANCE.md](GOVERNANCE.md).
- Obvious spam, ban evasion, or sock-puppet accounts are rejected.

On approval the maintainer:

1. Labels the issue `citizen` and closes it (registration issues), or replies
   “Approved 🎉” (Roll Call comments).
2. Adds the citizen to `data/citizens.json` via a PR:

```json
{
  "ada-lovelace": {
    "joined_day": 12,
    "status": "citizen"
  }
}
```

## Registering your vote

Voting power comes from one reaction: **🎉 on the Roll Call issue**. The
*voter census* workflow (`vote-count.yml`) reads those reactions and commits
them to `.github/voters.json`, which every workflow uses to verify
eligibility. Do this once:

> 1. Open the Roll Call issue.
> 2. React 🎉.
> 3. The census picks it up within minutes (or at the next scheduled census).

**Why two steps?** Registration proves who you are; the 🎉 reaction is the
durable, publicly auditable record that workflows can read without extra
permissions. Your vote stays valid as long as the 🎉 remains — don't remove it.

## Rights

| Right | Who |
|---|---|
| Comment & debate anywhere | Everyone with a GitHub account |
| Open issues | Everyone |
| Propose laws/buildings/budgets via PR | Citizens (verified against the census) |
| Vote 👍/👎 on proposals | Citizens |
| Vote in elections | Citizens |
| Stand for election | Citizens with ≥ 5 merged proposals |
| Be a maintainer/moderator | By appointment of existing maintainers |

## Verification (how the workflows check)

1. The proposal PR author must be in `.github/voters.json`.
2. The proposal file's `proposed_by` must match the PR author's GitHub login.
3. The simulation re-checks both before applying the proposal, so a stale
   census can never grant rights retroactively.
4. Votes are counted from GitHub reactions on the PR by maintainers at
   adoption time; duplicate votes are impossible (one reaction per account).

## Revocation

Citizenship can be revoked by maintainers for vote fraud, sock-puppeting,
harassment, or other Code of Conduct violations. Revocation = removing the
`citizen` entry from `data/citizens.json` and the 🎉 from the Roll Call (or
deleting the offending account's entry from `.github/voters.json` via PR).
Revocations are recorded in the git history like everything else.
