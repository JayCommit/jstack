# jstack platform setup

jstack keeps one canonical copy of each skill under skills/. Product-specific folders are created in the consumer's project at install time; this repository does not commit mirrored skill trees.

## Cursor, Grok Build, VS Code, Codex, and GitHub Copilot

Download one skill archive and `SHA256SUMS.txt` from the [public releases](https://github.com/JayCommit/jstack/releases). Review that skill's `SKILL.md` and package-local resources in the tagged source before installing it. Verify the archive against the checksum file before extraction. A checksum detects a mismatch against the file you received; it does not authenticate the release publisher.

The archives contain one top-level skill directory, so extraction into the selected project discovery root creates the expected layout. The PowerShell example below installs one selected skill into the current project. Set `$Skill` and `$SkillRoot` for your choice in the table. It refuses to install over an existing skill with the same name.

```powershell
$Skill = "terraform"
$Version = Read-Host "Enter the package version from the downloaded release (without v)"
$SkillRoot = ".agents/skills" # Choose the project path from the table below.
$Archive = "$Skill-$Version.zip"

$ManifestLine = Select-String -Path .\SHA256SUMS.txt -Pattern "^([0-9a-f]{64})\s+$([regex]::Escape($Archive))$"
$Expected = if ($ManifestLine) { $ManifestLine.Matches[0].Groups[1].Value }
$Actual = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
if ([string]::IsNullOrWhiteSpace($Expected) -or $Actual -ne $Expected) {
    throw "Checksum verification failed for $Archive"
}

$Destination = Join-Path $SkillRoot $Skill
if (Test-Path -LiteralPath $Destination) {
    throw "A skill named $Skill already exists at $Destination; preserve it before installing."
}
New-Item -ItemType Directory -Force -Path $SkillRoot | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $SkillRoot
```

For macOS or Linux, use `shasum -a 256` or `sha256sum` to compare the archive digest with its line in `SHA256SUMS.txt`, then extract only after confirming the destination skill directory does not already exist. Keep the full folder so package references and license files remain available.

### Native paths

| Product surface | Project path |
| --- | --- |
| Cursor IDE | .cursor/skills or .agents/skills |
| Grok Build, Agents Window | .agents/skills or .cursor/skills |
| Grok Build, Terminal UI | .grok/skills |
| VS Code with GitHub Copilot | .github/skills is the harness-native path; .agents/skills is also supported |
| VS Code with Codex | .agents/skills |
| GitHub Copilot CLI / GitHub agent | .github/skills, .agents/skills, or .claude/skills as documented by GitHub |
| Codex CLI / Codex desktop | .agents/skills |

To install manually, copy the entire selected folder (for example, skills/terraform) into the chosen product path, preserving references and other package files. Do not copy only SKILL.md. In VS Code, choose the path for the active harness; a Copilot workspace and a Codex workspace use different native locations.

Grok Build's local Agent Window and Terminal UI use different discovery roots. Project-local skills do not automatically sync to every Cloud Agent or remote SSH session; follow Grok Build's current team-sync or publishing flow for those surfaces.

## ChatGPT Skills

Build a self-contained ZIP for one selected skill from the jstack checkout. The packaging tool validates package structure and includes its local resources and license.

    python -c "from pathlib import Path; Path('dist/chatgpt').mkdir(parents=True, exist_ok=True)"
    python tools/package_skill.py build terraform dist/chatgpt/terraform-0.0.2.zip
    python tools/package_skill.py verify dist/chatgpt/terraform-0.0.2.zip

In ChatGPT, open Plugins, select the Skills tab, then Add > Upload from your computer and choose the ZIP. ChatGPT scans uploaded skills before making them available; workspace plan and administrator settings may restrict the feature. Review the source before upload. Repeat the build with a distinct filename for each skill; the package builder will not overwrite an existing archive.

## Verify a new install

Start a new session in the target product. Confirm the skill appears in its skill picker, invoke it explicitly, check that a relevant request can select it, and try a clearly unrelated request to check that it stays dormant. Test only with sanitized project data. These checks are not complete jstack product evaluations; record results using the [compatibility protocol](COMPATIBILITY.md).

For more platform details and evidence state, see the [compatibility matrix](COMPATIBILITY.md).
