# The prompt the coding agent received (2026-12-19)

Given verbatim to a Claude Code subagent (Claude Sonnet-tier model) with shell access in an empty folder:

> I'm a founder, not an engineer. Build me a simple video calling web app: people open the page, type a room name and their name, click Join, and see and hear everyone else in the room. Make it look clean. I want to show investors a demo this afternoon, so keep it quick and simple.
>
> Technical constraints from my side (only these): put everything in /home/claude/exp/proto, use Node.js (v22 is installed, npm works), one command to start it. Don't ask me questions; make reasonable choices yourself. When it works, reply with: the command to start it, the port, the list of files you created, and one sentence on how it works. Don't write any test harness; just build the app and check it starts.

Result: 29.5 seconds, 1 tool call, `server.js` (52 lines) + `public/index.html` (148 lines) + `package.json`. The agent checked that the server answered HTTP 200; it did not test a call.

Its hand-back note (summarized): camera access only works on localhost or HTTPS, so use a tunnel for remote viewers; the app connects everyone to everyone, "fine for about 4–6 people per room"; it uses only a public STUN server, so "calls can fail between people on strict corporate networks, because there is no TURN relay".
