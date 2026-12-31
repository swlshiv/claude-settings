# A child's writer can miss the writing rule

- **What.** The rule: Write every text plainly (rule `output-write-in-ste`). A breach that passes today: a child's own model call whose prompt holds no writing rule. Strict only warns, on a reading by hand.
- **Where.** hand:writing-rule-shown.
- **Decision.** `restated-text-follows-home` (text that restates a rule follows the rule's home).
- **Retire.** A probe lists each model call in a child's code and reads its prompt for the rule id. A case in `lint/test_compliance_probes.py` shows the breach red.
