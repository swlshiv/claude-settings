# Question cards, blind 2: notes

Designer kind: blind. Designer: waiting-card-r3-blind-2. Mockup: `waiting-card-r3-blind-2.html`.

This designer saw no current screen, code, spec or token file. So no item cites a file and symbol
for today's behaviour, and the mockup has no "Today:" labels. Every part is marked "New". Each
choice below is a proposal for the owner to cull.

Deep links: `#c=<concept>&s=<state>&t=<theme>`. Concepts: `thread`, `court`. States: `turn`
(default), `asked`, `picked`, `none`, `parkmenu`, `parked`, `bg`, `long`, `fresh`, `loading`,
`failed`, `empty`. Themes: `light`, `dark`; with no `t`, the system setting decides. Court on a
phone also takes `tab=triage` or `tab=parked`. `hide=thread` or `hide=court` hides a concept, and
so does the Hide button beside each concept in the mockup bar.

Sizes drawn: desktop at 1460 px, and phone at 390 px. The brief gives no phone height, so the
renders use 844 px.

## 1. Concept: Thread

What: the conversation comes first. Each question is a thread on one feed. Triage's opening post
is the question: background, facts and choices. Your messages and triage's replies follow it.
At the end of the thread, one composer holds every act. Select a choice and the button reads
"Send pick". Press None of these and it reads "Send none of these". With nothing selected it reads
"Send to triage". Park is beside it. On desktop a left rail lists the questions in a fixed order,
with a coloured ball for whose turn it is, and filters at the top. The open question sits in place
in the feed, and its neighbours are one 48 px row each.
Gain: this is closest to the owner's "comments board". One place to write, and the button names
what it sends. Order holds still, and a question never jumps.
Loss: the turn shows only as a ball colour, so the owner scans to find his turn. The choices and
the composer are far apart on a long thread.
Pick: one of the two concepts. See item 2.

## 2. Concept: Court (the bold one)

What: whose turn it is decides where a question sits. The screen has two courts split by a dashed
net. Yours is on the left and wide. Triage's is on the right and narrow. The question you are
answering opens in your court. Its choices sit side by side as columns, with What it does, Gain
and Loss on aligned rows, so you compare across. Send a message alone and the question crosses
the net to triage's court (state `asked`). It comes back when triage replies. Parked and answered
questions sit on a bench below. On a phone, a bottom tab bar switches between Yours, Triage's and
Parked.
Gain: "the ball is in AI's court" becomes the layout. The owner's left column is his whole to-do
list. The column compare is the fastest way to weigh two to four choices.
Loss: a question moves when its turn changes. That is the point, but a question you just wrote
on leaves your view. Three or four long choice columns get narrow below about 40 rem, so they
stack.
Risk: at a glance Court looks like a status board with two columns. It differs in three ways. The
columns mean whose move it is, not a stage of work. The question you act on opens inside your
column, with the compare. A message alone carries the question across the net, and a reply
carries it back. The owner judges whether that is new enough.
Pick: Court. It answers "whose turn" at the root, and it is the more compact of the two for
comparing.

## 3. Whose turn: a ball, not a word on each row

What: amber ball for your turn, blue for triage's, hollow ring for parked, green for answered.
The words "Your turn" and "Triage's turn" show once: on the rail filters (Thread), or on the court
headings (Court). Inside the open question a sentence says it: "Triage replied. Pick a choice, or
write back."
Gain: it meets the house rule that a label shows once (ux-label-once). A row costs no width.
Loss: a new reader must learn the two colours once.
Pick: keep.

## 4. A message alone hands the turn to triage

What: if the owner only writes, with no pick, no None of these and no park, the question goes to
triage's turn. In Thread the ball turns blue and a line says "Sent. Triage owes a reply." In Court
the question crosses the net.
Gain: this is the owner's own stated rule, made visible.
Loss: none seen.
Pick: keep. Owner grant: yes. It sets what a chat-only answer means for every question.

## 5. Acts are recorded in the conversation

What: a pick, a None of these or a park adds the owner's message with a tag: "None of these",
"Picked: Merge alone, with a lock", "Parked until Dec 10, 9:00 AM". The sample's first message
carries "None of these", because it opens with those words.
Gain: the thread is the whole history. Triage reads the act and the words together.
Loss: the act's name shows twice on the screen, once as the tag and once as its button.
Pick: keep. The tag is data. The house rule ux-one-plain-name asks one act to keep one name.

## 6. How a pick is sent

What: two models, one in each concept. In Thread you select, then press Send: two presses, with
an optional note. In Court one press on Pick sends it, with Undo for 9 seconds at the press. In
both concepts, None of these does not send at once: it moves focus to the composer, and the button
there reads "Send none of these", so the owner can say what he wants instead.
Gain: Thread is safe and takes a note. Court is fast, and the answer shows at the press (house
rule ux-answer-at-press).
Loss: Thread costs one extra press. In Court a note must be written before the press.
Pick: Court's one press with Undo. Hide this item by hiding a concept.

## 7. Background: lead paragraph first

What: the first paragraph shows, and "Read 3 more paragraphs" opens the rest in place (state
`bg`). In Court the lead is clipped to two lines until opened.
Gain: the owner reads why the question exists in one glance, and the rest costs no height.
Loss: the figures in paragraph 4 (6 of 212 merges) are hidden by default.
Pick: keep. Thread shows the whole first paragraph; Court clips it.

## 8. Facts

What: four facts, each a small label over a bold value. Thread puts them in a 2 by 2 box beside the
background. Court puts them in a strip of four under it.
Gain: each fact is one line to read, and it uses width, not height.
Loss: "Who waits, and who acts next" repeats part of the stopped line.
Pick: keep both, one per concept.

## 9. The recommended choice

What: a green outline and tint, with "Recommended: <reason>" under its name. In Court its Pick
button is filled.
Gain: the owner sees triage's advice and its reason in one place.
Loss: a filled button pushes toward the recommendation.
Pick: keep the outline and the reason. Drop the filled button if the owner wants a neutral
compare.

## 10. Park

What: Park opens a menu: In 2 hours, Tomorrow morning, Next week, Until I unpark it. A parked
question becomes a dashed row with its time and an Unpark control. In Thread it stays in place.
In Court it moves to the bench.
Gain: a park always has an end, or says that it has none.
Loss: the four times are this designer's guesses.
Pick: keep. The times need the owner's word.

## 11. After an answer

What: a picked question stays in place for the Undo time, then leaves the open list for
"Answered today". The next open question takes its slot.
Gain: it follows the house rule ux-order-holds-still.
Loss: none seen.
Pick: keep.

## 12. Long conversations

What: in state `long`, only the newest message shows, with "Show 3 earlier messages" above it.
Gain: the newest reply and the choices stay close.
Loss: one more press to read the history.
Pick: collapse only when the thread is longer than four messages. The sample has four.

## 13. Whole-list states

What: Loading shows grey rows and the words "Loading questions from triage…". Failed says "Could
not read the questions.", with Try again and a closed "What the server said". Empty says "Nothing
waits on you." with one control, "Write to triage". A question with no messages yet says "No
messages yet." above the composer.
Gain: loading and failed never look empty or done (house rule ux-unknown-is-not-empty).
Loss: none seen.
Pick: keep.

## 14. Phone

What: Thread is one column. Its composer sticks to the bottom of the open question, so Send, None
of these and Park sit under the thumb. Court shows one court at a time and uses a bottom tab bar.
Choice columns stack into blocks, each with its own Pick button.
Gain: the main acts sit in reach of the thumb (house rule ux-thumb-zone). There is no sideways
scroll.
Loss: in Court on a phone, the stacked choices lose the side-by-side compare.
Pick: keep.

## 15. Keyboard on desktop

What: `j` and `k` move between questions, `1` to `3` select or pick, `r` writes, `p` parks, and
Command+Return sends. The hints show once, in small type.
Gain: many questions in a row go fast with no mouse.
Loss: the keys are drawn but not built in the mockup.
Pick: keep.

## 16. "Where the answer goes" shows a step id

What: the fact reads "Step merge-queue", which is a record id on the screen.
Gain: the owner knows the step by that name.
Loss: house guidance ux-machine-text-hidden puts record ids behind a closed disclosure.
Pick: keep as given in the brief. Flagged for the owner.

## 17. The draft survives

What: text typed in the composer survives a change of state or concept in the mockup.
Gain: it follows the house rule ux-keep-what-was-made.
Loss: none.
Pick: keep. The built screen must keep the draft across reloads too.

## 18. Colour and type

What: system font only. Cool grey surfaces: dark `#1b1f26` page and `#232831` card; light `#eef1f5`
page and white card. The only accents are the turn colours (amber and blue), green for recommended
and gain, and red for loss and for the stopped line. All of them come from tokens.md roles; the hex
values are this designer's own choice, since tokens.md gives none.
Gain: colour carries meaning only. Dark is the polished theme.
Loss: the red square on the stopped line and the red loss sign share a hue.
Pick: keep.

## 19. An open point in the sample

What: the brief says the question was asked 1 day ago, but the owner's first message is dated
Dec 6. The mockup shows both, as given.
Pick: none. The owner or triage should say which date the page shows.
