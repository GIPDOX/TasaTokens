# Short rules (optional)

Text to paste at the end of your `CLAUDE.md` or `AGENTS.md`. It costs about 200 tokens in every session, so **measure before and after** (see the README): if it does not save anything in your work, remove it.

```markdown
## Efficient use of context
- Answer with the result first. No introductions or closing summaries.
- When showing code changes, show only the changed lines with a little context.
- Do only what was asked. Ask before adding features, refactors or extra files.
- In large files, search first and read only the range you need. Do not reread a file that has not changed.
- For tests and builds, use the program's own summary output when there is one (for example `-q`).
- To explore many files, use a subagent and bring back only the relevant paths and lines.
- Never cut, for brevity, security warnings, errors, irreversible steps or questions to the user.
```

Why this way:

- The text the model writes is a small part of the total; what weighs most is the context carried along. That is why the rules focus on reading less and doing only what was asked, rather than on telegraphic replies.
- In an independent test summarised in `docs/analisis.md`, asking for very short replies did not lower the total, and asking for only what was needed did.
- The last rule is there so that saving never costs important information.

Spanish version: [reglas.md](reglas.md).
