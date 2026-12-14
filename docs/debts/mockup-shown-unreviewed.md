# A mockup reached the owner without a design review

- **What.** On 2026-12-12 the waiting-page lane published a mockup to the owner with no design review. The owner found the spacing and wrapping broken: "The spacing / wrappings are a fucking mess" (16:05 CST, 2026-12-12). A design review run after that found it failing at 390, 954 and 1280.
- **Where.** Skill `waiting-page`, "Add a design" (`reference/designs.md`), the step that puts a mockup into an option. Skills `design-explore` and `design-review` hold the design gate that step skipped.
- **Decision.** `design-agents` (a lane that touches a screen gets a design reviewer after its builder).
- **Retire.** A mockup reaches the owner only after a design reviewer passes it. A check, or the `design-explore` skill, holds that.
