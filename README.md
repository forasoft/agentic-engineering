# Agentic Engineering by Fora Soft

Code, configs, agent skills and benchmarks from **Beyond Vibe Coding: AI-Native Software Engineering**, Fora Soft's article series on building production software with AI agents.

> AI can generate code. Engineering expertise is what turns that code into reliable, secure, scalable production software.

## What's here

This repository goes with the series on the [Fora Soft blog](https://www.forasoft.com/blog). When an article needs more than a short snippet, its working material lives here: the scripts we ran, the configs we used and the raw results behind the numbers.

Folders appear as articles are published:

| Folder | Contents |
|---|---|
| `articles/<slug>/` | Code, configs and raw data for one article |
| `fs-bench/` | FS-Bench: tasks from real multimedia engineering (WebRTC, FFmpeg/HLS, RTSP/ONVIF, video management systems), the harness and results |
| `skills/` | Reusable agent skills (`SKILL.md`) for software teams |
| `configs/` | Shared setups: local and cloud inference, coding agent CLIs, sandboxes |

## Ground rules

- **Measured, not promised.** Every number in an article comes with its method and raw data here, or is clearly marked as an estimate.
- **Dated.** Models and tools change every few weeks. Each folder states when it was tested and which versions were used. Treat model names as examples as of that date, not as lasting recommendations.
- **Defensive security only.** Security material covers testing our own software in isolated environments. No exploit recipes.

## Articles

| Article | Folder |
|---|---|
| [Agentic Software Development: How We Ship with AI Agents](https://www.forasoft.com/blog/article/agentic-software-development-fora-soft) | [`articles/agentic-software-development-fora-soft/`](articles/agentic-software-development-fora-soft/) |
| [MCP vs API: When AI Agents Need MCP (We Measured It)](https://www.forasoft.com/blog/article/mcp-vs-api) | [`articles/mcp-vs-api/`](articles/mcp-vs-api/) |
| [Agentic Coding at Team Scale: A Multi-Agent Pipeline](https://www.forasoft.com/blog/article/agentic-coding-multi-agent-pipeline) | [`articles/agentic-coding-multi-agent-pipeline/`](articles/agentic-coding-multi-agent-pipeline/) |
| [Agentic AI vs AI Agents vs AI Assistants: Who Holds the Loop](https://www.forasoft.com/blog/article/agentic-ai-vs-ai-agents-vs-assistants) | [`articles/agentic-ai-vs-ai-agents-vs-assistants/`](articles/agentic-ai-vs-ai-agents-vs-assistants/) |
| [AI MVP Development: A Demo in Hours, Production Takes Work](https://www.forasoft.com/blog/article/ai-mvp-development-demo-to-production) | [`articles/ai-mvp-development-demo-to-production/`](articles/ai-mvp-development-demo-to-production/) |
| [AI Agent Orchestration: Multica vs Paperclip vs LangGraph](https://www.forasoft.com/blog/article/ai-agent-orchestration-multica-paperclip) | [`articles/ai-agent-orchestration-multica-paperclip/`](articles/ai-agent-orchestration-multica-paperclip/) |
| [AI Software Development Cost: Tokens Are the Cheap Part](https://www.forasoft.com/blog/article/ai-software-development-cost) | [`articles/ai-software-development-cost/`](articles/ai-software-development-cost/) |
| [AI Agent Security: Sandboxing Coding Agents, Tested](https://www.forasoft.com/blog/article/ai-agent-security-sandboxing) | [`articles/ai-agent-security-sandboxing/`](articles/ai-agent-security-sandboxing/) |
| [Developer Productivity Metrics for AI Coding Agents](https://www.forasoft.com/blog/article/developer-productivity-metrics-ai-agents) | [`articles/developer-productivity-metrics-ai-agents/`](articles/developer-productivity-metrics-ai-agents/) |
| [Git Worktree for Parallel AI Agents: Commands and Our Test](https://www.forasoft.com/blog/article/git-worktrees-parallel-ai-agents) | [`articles/git-worktrees-parallel-ai-agents/`](articles/git-worktrees-parallel-ai-agents/) |
| [Claude Code Skills for Engineering Teams: What We Measured](https://www.forasoft.com/blog/article/claude-code-skills-engineering-teams) | [`articles/claude-code-skills-engineering-teams/`](articles/claude-code-skills-engineering-teams/) |
| [Self-Hosted LLM vs Cloud Inference: Cost, Privacy, Hybrid](https://www.forasoft.com/blog/article/self-hosted-llm-vs-cloud-inference) | [`articles/self-hosted-llm-vs-cloud-inference/`](articles/self-hosted-llm-vs-cloud-inference/) |
| [Uncensored LLMs and Abliteration: Risks for Security Teams](https://www.forasoft.com/blog/article/uncensored-abliterated-llm-risks) | [`articles/uncensored-abliterated-llm-risks/`](articles/uncensored-abliterated-llm-risks/) |
| [Best Local LLM for Coding (2026): 8 Models Tested](https://www.forasoft.com/blog/article/best-local-llm-for-coding) | [`articles/best-local-llm-for-coding/`](articles/best-local-llm-for-coding/) |
| [AI Agent Benchmark for Video Code: Inside FS-Bench v0.1](https://www.forasoft.com/blog/article/agentic-coding-benchmark-multimedia) | [`articles/agentic-coding-benchmark-multimedia/`](articles/agentic-coding-benchmark-multimedia/) |
| [AI Test Automation with QA Agents: We Seeded 10 Bugs](https://www.forasoft.com/blog/article/ai-test-automation-qa-agents) | [`articles/ai-test-automation-qa-agents/`](articles/ai-test-automation-qa-agents/) |
| [AI Unit Test Generation: Who Tests the AI's Tests?](https://www.forasoft.com/blog/article/ai-unit-test-generation-mutation-testing) | [`articles/ai-unit-test-generation-mutation-testing/`](articles/ai-unit-test-generation-mutation-testing/) |
| [Video Quality Testing: Catch Freezes, Lip-Sync and Lag in CI](https://www.forasoft.com/blog/article/automated-real-time-video-testing) | [`articles/automated-real-time-video-testing/`](articles/automated-real-time-video-testing/) |
| [AI Agent Memory: What It Fixes and How It Gets Poisoned](https://www.forasoft.com/blog/article/ai-agent-memory) | [`articles/ai-agent-memory/`](articles/ai-agent-memory/) |

## Benchmark

[`fs-bench/`](fs-bench/) — FS-Bench v0.1: local LLMs on WebRTC, HLS/FFmpeg and RTSP/ONVIF tasks with automatic checkers, plus tool-calling scenarios. Runs on a Mac with Ollama, no dependencies.

## About Fora Soft

Fora Soft has been building video and audio software since 2005: video conferencing, streaming and OTT, video surveillance, e-learning and telemedicine, with 250+ projects delivered. [forasoft.com](https://www.forasoft.com)

## License

[MIT](LICENSE). Use the code, configs and skills freely; a link back to the article is appreciated.
