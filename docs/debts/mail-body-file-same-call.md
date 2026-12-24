# A mail send whose body file the same call writes proves nothing

- **What.** A session that writes a body file and runs `mail send --body-file` in one shell call makes a real send that no guard counts, so the feedback guard blocks it once. Writing and sending in one call is likely in normal work.
- **Where.** `hooks/send_text.py` `_send_bodies`, which gives no body for a file that an earlier part of the same command writes.
- **Decision.** session-messages (messages to and from sessions).
- **Retire.** The guard reads a body written and sent in one call, shown by a case that is red first. Open PR 4689 (read a body the same command writes) does this for the send guard on the old messaging branch.
