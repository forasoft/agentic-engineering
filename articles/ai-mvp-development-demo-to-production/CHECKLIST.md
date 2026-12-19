# Is your AI-built prototype ready for production? (Fora Soft checklist, 2026-12-19)

Answer each line yes or no. Every "no" is work between your demo and a product real users can depend on.

## Security and data
- [ ] No API keys, database passwords or admin tokens in the frontend bundle or the repository
- [ ] Every database table and API endpoint checks who the user is and what they may see (row-level security, authorization middleware)
- [ ] Payment card data never touches your database (use the payment provider's hosted fields or tokens)
- [ ] Personal data is encrypted in transit (HTTPS everywhere) and at rest; you know where it's stored and for how long
- [ ] Inputs have size limits and validation on the server, not only in the browser
- [ ] Rate limits on login, signup, messaging and any endpoint that costs money (AI calls, SMS, email)
- [ ] Dependencies scanned for known vulnerabilities; a person reviewed the auth code line by line

## Architecture and scale
- [ ] You know the maximum load the current design can take, from a test, not a guess
- [ ] The design has a path past that limit (for video: an SFU instead of a peer-to-peer mesh)
- [ ] Staging and production are separate, with separate databases and backups you have restored at least once
- [ ] A restart or deploy doesn't drop every active user session or call

## Real-world conditions
- [ ] Tested on slow and lossy networks, behind corporate firewalls and NAT (for WebRTC: a TURN server)
- [ ] Tested on the oldest devices and browsers your users have
- [ ] Every failure shows the user a clear message and a way to recover, never a blank screen or a frozen tile
- [ ] Long-running behavior tested: memory after hours, reconnects, expired tokens

## Maintainability
- [ ] Someone on your team can explain every part of the code
- [ ] Automated tests cover the critical paths and run on every change
- [ ] Logs, error tracking and alerts exist, and someone reads them
- [ ] There's a written decision on what to keep from the prototype and what to rewrite

Score: 16–19 yes — close; harden and launch. 10–15 — plan a hardening phase before real users. Under 10 — treat the prototype as a specification and rebuild on a production architecture.

Want a second opinion? Book a 30-minute call with Fora Soft engineers: https://calendly.com/vadim-fora-soft/30min
