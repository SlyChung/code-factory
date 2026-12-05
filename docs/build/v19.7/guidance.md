# Current-model guidance, quoted (read 2026-12-05 through a fetch; exact to the rendered page)

PB = https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
MEM = https://code.claude.com/docs/en/memory.md

## 1. Give the reason
- PB, "Add context to improve performance": "Providing context or motivation behind your instructions, such as explaining to Claude why such behavior is important, can give Claude more information about your goals and help it deliver more targeted responses." / "Claude can generalize from the explanation." Example, less effective: "NEVER use ellipses"; more effective: "Your response will be read aloud by a text-to-speech engine, so never use ellipses since the text-to-speech engine will not know how to pronounce them."
- MEM says nothing on reasons; it asks for concrete instructions ("Use 2-space indentation" over "Format code properly").

## 2. Emphasis and aggressive wording
- PB, "Tool usage": "Claude Opus 4.5 and Claude Opus 4.6 are also more responsive to the system prompt than previous models. If your prompts were designed to reduce undertriggering on tools or skills, these models might now overtrigger. The fix is to soften any aggressive language. Where you might have said "CRITICAL: You MUST use this tool when...," you can use more normal prompting such as "Use this tool when..." instead."
- PB, "Overthinking and excessive thoroughness": "Remove over-prompting. ... Instructions such as "If in doubt, use [tool]" cause overtriggering."
- PB, "Migration considerations" 6: "Tune anti-laziness prompting: If your prompts previously encouraged the model to be more thorough or use tools more aggressively, reduce that guidance."
- PB, "Control the format of responses" 1: "Tell Claude what to do instead of what not to do".
- Caveat: PB's own samples still use MUST and Never; the guidance is against over-triggering wording, not capitals as such. MEM is silent on emphasis.

## 3. Rules that must always hold
- MEM, "CLAUDE.md vs auto memory": "Claude treats CLAUDE.md files and auto memory as context. They aren't enforced configuration. To block an action regardless of what Claude decides, use a PreToolUse hook instead."
- MEM, "Claude isn't following my CLAUDE.md": "If the instruction is something that must run at a specific point, such as before every commit or after each file edit, write it as a hook instead. Hooks execute as shell commands at fixed lifecycle events and apply regardless of what Claude decides to do."
- MEM, "Deploy organization-wide CLAUDE.md": "Use the file for guidance, and enforce rules with managed settings such as `permissions.deny`." / "CLAUDE.md instructions shape Claude's behavior but are not a hard enforcement layer."

## 4. Doing more than asked
- PB, "Overeagerness": "Claude Opus 4.5 and Claude Opus 4.6 have a tendency to overengineer by creating extra files, adding unnecessary abstractions, or building in flexibility that wasn't requested. If you're seeing this undesired behavior, add specific guidance to keep solutions minimal." Sample: "Only make changes that are directly requested or clearly necessary." / "Don't add features, refactor code, or make "improvements" beyond what was asked."
- PB, "Avoid focusing on passing tests and hardcoding": "If the task is unreasonable or infeasible, or if any of the tests are incorrect, please inform me rather than working around them."
- PB, "Ask Claude to self-check": "Claude Opus 5 is the exception: it verifies its own work well without explicit instruction, and verification instructions carried over from prompts tuned for earlier models can cause over-verification, adding tokens and latency. On Claude Opus 5, remove these instructions rather than rewriting them."

## 5. Subagents
- PB, "Subagent orchestration": "Claude's latest models orchestrate subagents natively. These models can recognize when tasks would benefit from delegating work to specialized subagents and do so proactively without requiring explicit instruction."
- PB, "Watch for overuse": "... might spawn them in situations where a simpler, direct approach would suffice." Damping prompt: "Use subagents when tasks can run in parallel, require isolated context, or involve independent workstreams that don't need to share state. For simple tasks, sequential operations, single-file edits, or tasks where you need to maintain context across steps, work directly rather than delegating."

## 6. Prompt formatting shapes output formatting
- PB, "Match your prompt style to the output you want": "The formatting style used in your prompt might influence Claude's response style. ... For example, removing markdown from your prompt can reduce the volume of markdown in the output."

Not read: the hooks guide, the per-model Opus 5 and Fable 5.x pages, "Controlling subagent spawning", "Task scope and over-verification".
