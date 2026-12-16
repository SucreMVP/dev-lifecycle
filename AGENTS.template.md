## Development lifecycle

For code changes and delivery, use the installed `dev-lifecycle` skill if available. For reviews and health checks, remain read-only. Respect existing project rules and the user's authorization.

- Coordinate one writer per repository. Reuse the permanent checkout and an owned short-lived task branch. Additional worktrees require a reason, isolated resources, an owner and a cleanup plan.
- Verify the exact candidate, existing compatibility, localhost when affected, tests, required reviews and CI before merging. Keep a development log. After landing, fast-forward the permanent checkout and verify the running revision and target branch checks.
- Clean up only verified, owned task resources within scope. Preserve unmerged work, archives, credentials, user data, volumes and released versions. Low disk space triggers review only.

### Optional dual branch policy

Adopt this section only for repositories using two permanent branches. Commit `.dev-lifecycle.json` with `{"integration":"dev","stable":"main"}` at the root, adapting both names consistently. Start tasks from dev, open ordinary PRs into dev and return the permanent checkout to dev. Keep both branches. Require explicit user approval per repository and batch before proposing or merging to main. Verify the full diff and exact SHAs, preserve history for full promotions, verify CI on both sides and synchronize stable changes back to dev. Neither installation nor this template grants write or release authority.
