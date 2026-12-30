# How the agent team works

Agreed with the author on 30 Dec 2026 (D-0195). The full proposal is in the author's
`Documents/Quant/agent-team-plan.md`. This page is the short version for anyone working in this repo.

## Roles

| Role | Where it is defined | Writes code? |
|---|---|---|
| Team lead | the main Claude session | merges the developers' work into one branch, opens the PR |
| Product owner | `.claude/agents/product-owner.md` | no; writes the brief |
| Business analyst | `.claude/agents/business-analyst.md` | no; writes the acceptance checks |
| Frontend developer | `.claude/agents/frontend-dev.md` | yes, `frontend/` |
| Backend developer | `.claude/agents/backend-dev.md` | yes, `backend/` |
| Data engineer | `.claude/agents/data-engineer.md` | yes, data and figure scripts |
| QA & reviewer | `.claude/agents/qa-reviewer.md` | no; runs every gate, reviews the diff cold |

## Flow

1. The author asks for something.
2. **Product owner** writes `planning/briefs/<date>-<name>.md`. **The brief goes to the author first.**
   Nothing is built until the author says yes and answers its open questions.
3. **Business analyst** adds numbered acceptance checks and a touch list to the same brief.
4. **Team lead** splits the touch list into tasks. Developers whose areas do not overlap work at the same
   time, each in its own git worktree.
5. **QA & reviewer** gets the branch and the acceptance checks only, never the developers' reasoning.
6. **Team lead** fixes or sends back what QA found, opens one PR, and sends one reply to the author.
7. The author merges and says "deploy". No agent merges, pushes to main or deploys.

## Limits

- At most about six agents per milestone. Small fixes skip the team and are done directly.
- Heavy laptop runs still need the author's yes first.
- A permission the classifier refused stays refused for every agent.
- The pilot is Lesson 7 (course step 7: the paper's list effect). The team stays only if the pilot is
  faster and QA catches more than the usual way.
