# Branch protection

Local hooks and agent permissions run on Denys's machine and can be bypassed: a disabled hook, an agent without the guard, a manual mistake. The last line of defense is on GitHub: the default branch accepts changes only through a pull request with green CI.

This document **prepares** that protection. Applying it changes repository settings, so an agent applies it only with Denys's explicit approval for that specific repository.

## What the GitHub server enforces

| Rule | Effect |
|---|---|
| `pull_request` | No direct pushes to the default branch; every change goes through a PR. |
| `required_status_checks` | A PR cannot merge until CI passes on the latest commit (`strict`: the branch must be up to date). |
| `non_fast_forward` | Force-push to the default branch is rejected. |
| `deletion` | The default branch cannot be deleted. |

Rulesets are available on GitHub Free for **public** repositories. Private repositories need GitHub Pro, Team, or Enterprise; on Free the API returns `403 Upgrade to GitHub Pro`.

## Who approves

GitHub never lets an author approve their own pull request. Choose a profile based on how agents authenticate:

- **Profile A — agents use Denys's own `gh` login (current setup).** Require a PR and green CI, with 0 approvals. GitHub then blocks direct pushes, force-pushes, and merges with red CI, even from an agent. It **cannot** tell an agent's merge from Denys's merge, because both use the same token; the local guard (`gh pr merge` needs approval) covers that gap.
- **Profile B — agents use a separate GitHub account (recommended once agents open PRs routinely).** Create a machine account, add it as a collaborator with **Write** (not Admin), and authenticate agent sessions with it (`gh auth login` in the agent environment, or a fine-grained token scoped to the repository with Contents and Pull requests read/write). Require 1 approval and last-push approval. The agent can push branches and open PRs; only Denys can approve, so only Denys effectively merges. GitHub allows one free machine account per person.

Do not give agents an admin token: admins can edit or delete rulesets.

## Apply (Profile A)

Replace `OWNER/REPO`. The check names must match the CI job names exactly (`Static checks (ubuntu-latest)` and `Static checks (windows-latest)` for this Harness). If a check name never reports, every PR stays blocked.

```powershell
$Ruleset = @'
{
  "name": "protect-default-branch",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "pull_request", "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": true } },
    { "type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [
          { "context": "Static checks (ubuntu-latest)" },
          { "context": "Static checks (windows-latest)" } ] } }
  ]
}
'@
$Ruleset | gh api --method POST repos/OWNER/REPO/rulesets --input -
```

For **Profile B**, set `"required_approving_review_count": 1` and `"require_last_push_approval": true`.

## Verify and roll back

```powershell
gh api repos/OWNER/REPO/rulesets
gh api repos/OWNER/REPO/rules/branches/main
```

A test: `git push origin HEAD:main` from a scratch commit must be rejected with `GH013: Repository rule violations`.

To remove the protection, take its `id` from the list and run `gh api --method DELETE repos/OWNER/REPO/rulesets/<id>`. That also needs Denys's approval.
