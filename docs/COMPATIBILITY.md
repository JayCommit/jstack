# jstack platform compatibility

**Documentation reviewed: 3 December 2026.** Recheck product routes before each public release. These are documented integrations, not runtime compatibility claims.

| Product surface | Supported route | Evidence |
| --- | --- | --- |
| OpenCode CLI 2.2.6 on Linux | Project packages under `.opencode/skills` | Experimental. The local skill catalog returned all nine installed draft packages with matching paths and descriptions. Model activation and output quality remain unmeasured. |
| Cursor IDE | Project skills under .agents/skills or the native .cursor/skills path | Official product documentation reviewed; no jstack runtime trial |
| Grok Build, Agents Window | Project .agents/skills and .cursor/skills | Official product documentation reviewed; no jstack runtime trial |
| Grok Build, Terminal UI | Project .grok/skills | Official product documentation reviewed; no jstack runtime trial |
| VS Code with GitHub Copilot | Native project path .github/skills; .agents/skills is available through supported discovery settings | Official editor documentation reviewed; no jstack runtime trial |
| VS Code with Codex | Project path .agents/skills | Official editor and Codex documentation reviewed; no jstack runtime trial |
| GitHub Copilot CLI and agent surfaces | Project .github/skills, .agents/skills, or .claude/skills | Official GitHub documentation reviewed; no jstack runtime trial |
| Codex CLI and desktop app | Project .agents/skills | Official OpenAI documentation reviewed; no jstack runtime trial |
| ChatGPT standalone Skills | Upload a selected package ZIP from Skills > Add > Upload where the workspace feature is enabled | OpenAI upload route documented; no jstack import or runtime trial |

Each jstack package uses the open Agent Skills layout: one folder with SKILL.md and any package-local resources. Product discovery locations and account availability differ. See the [platform setup guide](PLATFORMS.md) for commands and exact distinctions.

The [v0.0.2 preview](https://github.com/JayCommit/jstack/releases/tag/v0.0.2) provides checksum-listed ZIPs for all nine skills. Use one skill at a time and inspect it before installation. For repeatable installs, select a published tag or a later reviewed commit.

Grok Build does not automatically synchronize local project skills to every Cloud Agent or remote SSH session. Copilot CLI, Copilot in VS Code, GitHub-hosted agents, and Codex in VS Code are separate surfaces; verify the exact harness and settings.

ChatGPT standalone skill access depends on the plan and workspace administrator settings. OpenAI's public plugin directory is a separate distribution channel; jstack has not been submitted there.

## Official references

- [Agent Skills specification](https://agentskills.io/specification)
- [Cursor agent best practices](https://cursor.com/blog/agent-best-practices)
- [Cursor Agent Skills release notes](https://prod.cursor.com/changelog/2-4)
- [VS Code Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)
- [GitHub Copilot CLI skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
- [Grok Build Agents Window skills](https://docs.grok.com/build/agents-window/skills)
- [Grok Build Terminal UI skills](https://docs.grok.com/build/features/skills-plugins-marketplaces)
- [Codex and ChatGPT skills](https://learn.chatgpt.com/docs/build-skills)
- [ChatGPT skill uploads and account controls](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)

## Evidence states

- **Documented:** primary product documentation describes the capability; jstack has not demonstrated it.
- **Experimental:** at least one local trial exists, but coverage or prerequisites are incomplete.
- **Verified:** the exact skill version passes the current protocol on the named product, surface, model, OS, and settings; a sanitized record is linked.
- **Unsupported:** a verified constraint prevents the workflow; document the reason and alternative, if any.

Skill maturity (draft / experimental / stable) is separate from product compatibility. A stable skill can remain unsupported on a particular product.

## Trial procedure

1. Use an isolated test project and synthetic input. Copy only the selected full skill folder into the product's documented discovery location.
2. Verify discovery, explicit invocation, expected automatic activation, and an unrelated task that should not activate it.
3. Verify package-local references and any required scripts in the target runtime.
4. Run the behavioral cases and record version, settings, results, and limitations under the evaluation protocol.
5. Exercise removal or replacement with the previous known-good version; record the result.

The [local release tooling](RELEASING.md#build-and-check-a-local-artifact) creates and verifies individual skill archives. It does not choose host paths or prove activation.
