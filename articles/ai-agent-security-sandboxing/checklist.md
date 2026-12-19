# Checklist: 15 controls before AI coding agents run unattended

From [AI Agent Security: Sandboxing Coding Agents, Tested](https://www.forasoft.com/blog/article/ai-agent-security-sandboxing) (Fora Soft, checked 2026-12-19).

| # | Control | Done when |
|---|---|---|
| 1 | Agent runs in a container or VM, not on the host | No host home folder mounted |
| 2 | Non-root, capabilities dropped, no-new-privileges | Container inspect shows it |
| 3 | No docker socket in the sandbox | Not mounted |
| 4 | Egress allowlist | Unknown host requests fail |
| 5 | No long-lived secrets in env or workspace | `printenv` shows nothing sensitive |
| 6 | Short-lived, scoped tokens where needed | Expiry in hours, one repo or account |
| 7 | CI, git hooks and agent config read-only to the agent | Write attempts fail |
| 8 | Push, CI changes, new deps and new hosts need a person | Approval list configured |
| 9 | No path to production | No prod credentials anywhere in the pipeline |
| 10 | MCP servers allowlisted and pinned | Lockfile and review record exist |
| 11 | Agents told to report suspicious instructions | System prompt or skill includes it |
| 12 | Tool calls and network requests logged | You can replay yesterday's run |
| 13 | Per-run limits on time, tokens and tool calls | A looping run gets killed |
| 14 | Injection test repo in your CI | Our fixture or yours fails safely |
| 15 | Monthly review of tools, defaults and allowlists | Date of last review recorded |
