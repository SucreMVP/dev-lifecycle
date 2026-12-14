## Development lifecycle

For code changes and delivery, use the installed `dev-lifecycle` skill if available. For reviews and health checks, remain read-only. Respect existing project rules and the user's authorization.

- Coordinate one writer per repository. Reuse the permanent checkout and an owned short-lived task branch. Additional worktrees require a reason, isolated resources, an owner and a cleanup plan.
- Verify the exact candidate, existing compatibility, localhost when affected, tests, required reviews and CI before merging. Keep a development log. After landing, fast-forward the permanent checkout and verify the running revision and mainline checks.
- Clean up only verified, owned task resources within scope. Preserve unmerged work, archives, credentials, user data, volumes and released versions. Low disk space triggers review only.
