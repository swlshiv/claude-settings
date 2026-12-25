# An owner quote can be reused as a grant for another topic

- **What.** On 2026-12-23, from about 05:53 to 07:18 CST, a session took a line the owner typed on 2026-12-21 at 17:17 CST, about the compliance recall test on a copy of banchi, as his yes to a CI change in banchi. It put that yes in two agent briefs and in a reply to the owner. None of the three gave a time or a topic. No banchi change was made. No check reads an owner quote in an agent brief for its time and its source line.
- **Where.** The agent briefs a session writes, and its replies to the owner. The owner's messages are in the repo's feedback log.
- **Decision.** `owner-feedback-inbox` (the log of the owner's messages, which a check can read).
- **Retire.** A brief that quotes the owner as a grant with no date and time is refused, and a guard test holds that case.

Seen: 2026-12-23 x1
