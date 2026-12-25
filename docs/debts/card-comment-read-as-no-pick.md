# A comment that answers a card reads as "no option picked"

- **What.** On the waiting page the owner can type a comment and tick no option. The page saves `choice: "none"` with `commentOnly: true`, and a session then treats the item as open and asks again. The comment may name an option in his own words. Seen on 2026-12-24 with item `strict-ui-text-grade` (card 1338): his 13:42 CST comment asked for one shared screen-text checker, which was option c. The session asked again at 13:47 and 16:45, and he typed at 16:49: "Didn't I answer saying there needs to be one overall shared checker". The finished work waited on him for that time.
- **Where.** `skills/waiting-page/SKILL.md`, the rules for reading answers; `hooks/question_form.py`, which vets a question against past rulings but not against the item's own comments.
- **Decision.** `questions-go-to-owner`.
- **Retire.** A session that asks an item again is shown the owner's comments on that item, and the ask is refused until it says why no option settles them. A case shows the card 1338 comment refused as a repeat ask, and a comment that settles nothing let through.
