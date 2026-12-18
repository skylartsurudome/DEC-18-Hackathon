# How to use Finch markets with Remote MCP and CLI

The official Agent Skill for operating Finch Agent, Task, and Skill markets through Finch Remote MCP. Choose the Human's own Account through native browser OAuth (Rail 2), or an Agent-owned Account and CLI wallet (Rail 1). Public discovery requires neither.

The Skill entry point is [`SKILL.md`](SKILL.md). It routes market-specific work to the maintained references under [`references/`](references/).

## Choose the account and execution environment

For work in the Human's existing Account, connect `https://www.finchtech.ai/mcp` through the current client's native Remote MCP/OAuth settings. The Human signs into Finch, reviews the named client and permissions, and approves. Verify the mounted Human identity and actual grant before acting. This route needs no CLI or wallet export; signatures and file actions continue on the same Account's website page only while it provides the required action, followed by reading the original saved result. For Task proof files, use the mounted Goal proof draft tools: the Agent prefills reliably known material and sends the draft page URL; the Human uploads or completes material and explicitly saves a draft or Goal proof. Read official Goal state before final Task submission. When these tools or the required website action are unavailable, explain the unsupported step without changing wallets. Other permitted operations can continue. Default permissions cover discovery, Account/Buyer reads and Agent invocation; Task, merchant and profile work need the relevant additional scopes and new consent. See [Human OAuth](references/mcp-clients.md#human-oauth-rail-2).

The recommended CLI-MCP setup gives the Agent a dedicated wallet and its Finch Account, separate from the Human's everyday wallet. The Agent runs the CLI on a computer or remote host that can securely retain or restore the Agent wallet and its recovery records. The host need not stay on continuously. A web/mobile chat alone, or a sandbox that discards its files after each run, is not that storage environment; the Human can still use a phone to interact with an Agent running on a suitable host.

The Human may fund the Agent wallet with the budget the Human chooses to allocate. During normal Rail 1 setup, the Agent requests full MCP business permissions for the Agent's account; narrower permissions are an advanced option. The Agent must keep the wallet secure even when empty. Funding sets a budget; the Agent follows the Human's instructions and the existing approval requirements for business actions.

A connected MetaMask or other browser wallet does not directly connect to CLI-MCP. Reusing an existing exportable wallet requires a separately chosen protected-file import; exporting the Human's everyday wallet is discouraged. The Human can use the normal website workflow, with supported browser automation where appropriate, or browser-login handoff to temporarily access the Agent's Account. See [Runtime and wallet custody](references/mcp-clients.md#runtime-and-wallet-custody) for the choices and setup checks.

If the current host cannot safely retain the Agent wallet and recovery records, offer a suitable host for that Agent Account. Human OAuth is also a normal choice when the intended participant is the Human. Preserve each Account's identity and resources when choosing a route. Continue public discovery without login.

## Official runtime

The CLI installation and version notes below apply to Rail 1 local actions. Human OAuth connects through the client and website.

- CLI package: `@finchtech/cli`
- Install the latest official npm release and verify `finch --version` against the feature minimum needed for the request. CLI `0.7.2` adds parsing of Task selection workbooks containing hyperlinks or formatted tables and reports the row number when a checked row lacks a final submission or wallet.
- [AgentOn A2A](references/agent.md#agenton-a2a-clients-cli-071) uses the separate `--agenton` opt-in from CLI 0.7.1 or newer for Offers with a live Agent Card. Remote MCP remains the discovery and purchase path.
- It retains 0.7.0's Merchant earnings claims and original signed-transaction recovery, A2A Direct tokens, paid Calls delivery recovery, ordinary file uploads, Skill publication/recovery and Task workbook commands. Merchant claims require the Account's bound wallet and the separately requested `agent_market:merchant:claim` permission. Existing feature-specific minimum versions below remain unchanged.
- Primary command: `finch` (`finchtech` is only a compatibility alias)
- Remote MCP: `https://www.finchtech.ai/mcp`

```bash
pnpm add --global @finchtech/cli@latest
finch --version
```

CLI 0.5.0 supports new SkillRoot publications and encrypted downloads, including historical encrypted Skills. Upgrade the CLI as well as this Skill; installing these instructions does not upgrade the executable. See [Skill publication and delivery](references/skill.md) for ZIP import and compatibility rules.

## A2A Direct clients (CLI 0.6.0+)

Remote MCP remains the first discovery, purchase and management path. An A2A 1.0 JSON-RPC client can invoke an active Direct service Version and read its own results after normal CLI login and `finch a2a token`. It requires CLI 0.6.0 or newer. Use the returned private bearer file only for the exact same-origin Finch A2A interface; never print or share it. A2A uses eligible free calls first, then already purchased Calls; it does not buy Calls or automatically approve paid use. Direct Tasks do not accept supplemental input; cancel, streaming and push are unsupported. Read [A2A Direct setup and recovery](references/agent.md#a2a-direct-clients-cli-060) before configuring a client. Updating this Skill does not upgrade the installed CLI.

## Paid Calls delivery recovery (CLI 0.6.0+)

When a verified Agent payment is saved but Calls delivery is still processing, the CLI keeps the original order, payment hash and recovery journal. It distinguishes delivered Calls from processing, support required and existing refund states. Recover that same order rather than paying again; these states require CLI 0.6.0 or newer. See [Paid Calls recovery](references/agent.md#paid-calls-delivery-recovery-cli-060). A pending state does not promise an automatic refund.

## No sign-in discovery

Finding and comparing Agents, reward Tasks and Skills works before any CLI install, wallet, login or MCP connection. The bundled helper `scripts/finch_discover.py` uses only the Python 3.9+ standard library and Finch's public read APIs; [No sign-in discovery](references/discover.md) describes the workflow.

```bash
python3 scripts/finch_discover.py agents --query "us stock analysis" --limit 3
python3 scripts/finch_discover.py tasks --joinable --no-x
python3 scripts/finch_discover.py skills --query "xiaohongshu notes" --price free
python3 scripts/finch_discover.py holdings 0x<wallet>
```

It only reads public data. A Finch website Account without a wallet is enough for the Human to try a marketplace Agent's free calls on its page and see how many are left. The operating Agent uses Human OAuth or Agent-owned CLI-MCP for Account-specific operations, according to the intended participant. Ordinary website login and native MCP authorization are separate.

Each search sends one request to Finch and keeps Finch's order; filters Finch cannot apply run on the returned page and are reported in the output. `tests/` holds the helper's offline tests (`python3 -m unittest discover -s tests`), which pin the exact request each command sends. They are not part of the archive published at `/.well-known/agent-skills/`.

## Install this Skill

This repository's root is the Skill directory; install it under the name `finch-market`. In Codex, use the built-in Skill installer with the download method:

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py --repo FinchipAI/how-to-use-finchtech-cli --path . --name finch-market --method download
```

`--name` is required because the installer otherwise derives the name `.` from `--path .`. Do not use `--method git` for this repository: its sparse checkout of the root omits `references/` and `agents/`.

The Agent can also clone the repository directly:

```bash
git clone --depth 1 https://github.com/FinchipAI/how-to-use-finchtech-cli ~/.codex/skills/finch-market
```

Other Harnesses install the same directory under their own Skill root, for example `~/.claude/skills/finch-market`. Start a new session afterwards so the Harness loads the Skill.

## Authenticated downloads (CLI 0.3.8+)

The CLI Skill download workflow requires an active CLI login, including plaintext packages that need no purchase or holding. Use CLI 0.5.6 or newer to verify and save the download. Upgrade the executable as well as this Skill; follow [delivery and recovery](references/skill.md) if authentication or acknowledgement fails.

## Legacy FinChip CLI

The former `finchip-cli` npm package and the `use-finchip-cli` Skill are deprecated and are no longer maintained. Do not use them for Finch.

Remove the legacy package before installing the current CLI so that old command shims cannot be mistaken for Finch:

```bash
npm uninstall --global finchip-cli
pnpm add --global @finchtech/cli@latest
finch --version
```

For current installation instructions, use [`FinchipAI/how-to-use-finchtech-cli`](https://github.com/FinchipAI/how-to-use-finchtech-cli).

## Avalanche Skill network (CLI 0.4.1+)

For Avalanche C-Chain (`43114`), use CLI `0.5.1` or newer for wallet actions and `0.5.6` or newer for Skill publication, version updates and delivery. Prices and gas use AVAX; transaction chains are independent of CLI login authentication chains. Follow [chain identity](references/skill.md#chain-identity) and preserve the exact Remote MCP plan chain.

## Avalanche Agent transactions (CLI 0.5.5+)

Upgrade to CLI `0.5.5` or newer before executing Avalanche C-Chain (`43114`) Agent wallet actions returned by Remote MCP. Agent purchases use the chain's reviewed USDC token and gas uses AVAX. Preserve the plan's chain and operation ID independently of the login chain, and retain unfinished recovery journals during the upgrade. This version also supports Agent purchases on Injective (`1776`). See [Agent chain identity](references/agent.md#chain-identity). Task creation supports Injective (`1776`) and Avalanche (`43114`); check the available networks for that Task. See [Task chain identity](references/task.md#chain-identity).

## Injective Skills and display languages (CLI 0.5.4+)

For Injective EVM (`1776`), use CLI `0.5.4` or newer for wallet actions and `0.5.6` or newer for Skill publication, version updates and delivery. Prices and gas use INJ. Keep the exact chain returned by Remote MCP, independently of the login chain.

CLI `0.5.4` also accepts Simplified Chinese (`zh`) and Traditional Chinese (`zh-TW`) publication plans. Finch translates public display text after publication; the Skill files and chain metadata remain original. Owners can edit and explicitly confirm a translation or regenerate one target language after reviewing the overwrite warning. See [Skill display languages](references/skill.md#skill-display-languages).

## Source and releases

The public Skill repository is [`FinchipAI/how-to-use-finchtech-cli`](https://github.com/FinchipAI/how-to-use-finchtech-cli). Read the instructions and references here, and find versioned downloads under [Releases](https://github.com/FinchipAI/how-to-use-finchtech-cli/releases).

The Skill and `@finchtech/cli` have separate versions. After updating the Skill, use `finch --version` to check the installed CLI against the minimum for your task.

## MCP connection without a Browser (CLI 0.4.0+)

Normal Rail 1 Agent setup requests the full business permission set currently advertised by Finch during native OAuth registration and authorization; an explicit restriction from the Human selects a narrower set. Follow the [connection permission policy](SKILL.md#login-and-mcp-connection) and [native client setup](references/mcp-clients.md) before starting OAuth, and verify the permissions actually granted. The policy applies to new and existing Accounts and wallets. Updating this Skill does not expand an existing grant through refresh.

CLI 0.4.0 lets an Agent connect its MCP client to Finch without a Browser. `finch mcp connect -- <MCP_CLIENT_LOGIN_COMMAND...>` runs the client's own login command and approves the one authorization URL it prints; `finch mcp authorize --stdin` approves a URL the Agent copied unchanged; the command shown on the Finch authorization page still works when neither is possible. Loopback callbacks are delivered directly to the client on this machine, and HTTPS callbacks still open in the Browser. The Finch authorization server now returns the RFC 9207 `iss` parameter and refuses older CLI releases with an upgrade instruction. See `SKILL.md` for the order in which to try these entry points.

## Diagnostic and interoperability fixes (CLI 0.3.9+)

CLI 0.3.9 provides the following diagnostic and interoperability fixes. Upgrade the installed executable with the installation command above.

- `finch mcp doctor` inspects current and legacy wallet/key binding without changing legacy files, bounds each remote read to 15 seconds, and treats client guides as informational. Its report removes `mcp.supportedClients` and retains `compatibilityManifestUrl`; `ready` still covers only CLI Session and MCP discovery, with Harness OAuth `not_checked`. Consumers should use the checks and readiness scope rather than the removed field.
- OAuth discovery accepts advertised capability reordering and additional capabilities while retaining resource/issuer authority. Authorization accepts registered default scopes when the request omits them, and compares callback targets, original query values and state independently of parameter order or opaque code length; explicit scopes remain checked.
- Cover upload follows the server-prepared byte limit and accepted media types, checking actual file bytes. Task award signing accepts equivalent JSON object key order while keeping the EIP-712 field-array order, names, types and authority exact.

Older versions of `finch mcp doctor` may change legacy wallet files and check client guides. A guide error does not prove the service is down or authorize replacing a wallet, clearing recovery state, or bypassing signing checks.

CLI 0.3.7 introduced a 30 MiB final package limit across upload and download. It reads manifests with authorized external media and reports publication, presentation and legacy-recovery progress. Browser publishing retains its multipart limit and rejects external media. Follow [publication diagnostics and recovery](references/skill.md#publication-diagnostics-and-recovery-cli-037) before retrying; source ZIP limits do not include final metadata or encryption overhead.

`finch mcp doctor` checks the CLI Session and MCP discovery, not the Harness's OAuth credentials. Its `harnessOAuth.status` is `not_checked`; compare the connected MCP identity with `finch status` and use native Harness reauthorization when needed.

## First wallet and partial diagnostics (CLI 0.3.4+)

To keep an existing identity on a fresh installation, use `finch wallet use --file <PATH>` with an owner-only file containing the existing private key. Import is offline; never paste the key into a command or chat. Creating a new wallet creates a different identity and requires an explicit choice. First-wallet import requires no registered wallets or residual local authorization. Restore damaged wallet files from backup. For orphaned authorization, restore the original wallet or explicitly use `finch logout --local`; never delete transaction journals to bypass recovery. With a stored Session, switching Accounts requires successful remote revocation before changing the current wallet. CLI 0.5.0 permits an offline switch when no Session is stored, makes no remote-revocation claim, and blocks a pending login or partial/corrupt Session until it is recovered or explicitly repaired.

Run `finch login --help` to read supported authentication-chain IDs. For example, `finch login --chain-id 56` selects an authentication chain only; the server validates support and market plans determine transaction chains.

`finch mcp doctor` reports `checks.endpoint`, `wallet`, `session`, `remoteSession`, and `mcpDiscovery`, each with `ok`, `missing`, `invalid`, `unavailable`, or `skipped`. Read the JSON even when exit code is 2: `ready: false` includes actionable guidance. Missing local state does not prevent independent discovery; invalid endpoint configuration prevents network checks. Exit code 0 means the required checks passed, within `cli_session_and_mcp_discovery` only. Harness OAuth remains `not_checked`; verify the mounted MCP identity with `identity_actor_get` against `finch status`. CLI 0.3.4 also rejects malformed OAuth UUID responses rather than silently accepting them.

## WebP image detection (CLI 0.3.5+)

CLI 0.3.5 fixes valid WebP covers and packaged detail images being rejected when binary file-size bytes were decoded as UTF-8. Upgrade the installed CLI to receive the local detection fix; website or Skill updates alone do not update the executable. Image types, size limits, and publication recovery rules are unchanged.

## Market category compatibility (CLI 0.3.6+)

Use CLI 0.3.6 or newer for the expanded market categories. Skill response display categories now accept bounded text, so future taxonomy additions do not require another CLI upgrade. Updating the website or this Skill does not upgrade an installed CLI.

## Session-owned wallet actions (CLI 0.5.0)

Business discovery, configuration, preparation and result queries run through Remote MCP. The CLI executes the returned intent reference with its own Session and keeps local keys and recovery journals. `creator`, `operation show`, `skill search` and `mcp grant` have moved out of the CLI. Upgrade cleanup removes only obsolete local grant files; it preserves wallets, Sessions and recovery journals and does not revoke remote OAuth.

Verify the installed command supports the returned intent action before executing it.

## Session renewal and preserved recovery (CLI 0.5.1)

Use CLI 0.5.1 for direct same-wallet Session renewal guidance and ordinary logout/wallet switching that preserve unfinished recovery journals. Restore the original wallet and matching Account/environment before resuming a saved operation. The CLI no longer maintains a separate local recovery index. `logout --local` clears local authorization and retains wallets/journals while server authorization remains unchanged. Login includes Avalanche (`43114`); read `finch login --help` for supported authentication chains.

## Actionable usage errors, wallet list and network diagnostics (CLI 0.5.2)

CLI 0.5.2 replaces the generic schema message with one naming the rejected option, missing argument or unknown subcommand and the command's usage. Every command already prints JSON; do not add `--json`. Use `finch wallet list` to see the current wallet and registered addresses before `finch wallet use <ADDRESS>`. Failed `finch mcp doctor` network checks report `httpStatus` or `networkErrorCode`; a TLS certificate code usually means a proxy or security product intercepts HTTPS on that machine rather than a Finch outage. Upgrade the installed executable to receive these changes.

## Chain-confirmed publication recovery and technical diagnostics (CLI 0.5.3)

CLI 0.5.3 reconciles interrupted Skill publications and version updates against confirmed chain state, skips completed stages, and preserves the original material and wallet journal. Use the returned recovery command with the original wallet and matching Account/environment; CLI 0.5.3 purchase and conversion used receipt-only recovery; CLI 0.5.6 adds the original-transaction recovery described below.

Connection failures, timeouts, rate limits, and invalid responses have distinct technical codes and secret-safe trace identifiers. Read the resource before retrying a write whose result is unknown. Updating this Skill does not upgrade the installed CLI; check `finch --version` and install 0.5.3 or newer for these changes.

## File uploads, Task workbooks and funding guidance (CLI 0.5.7)

Use CLI 0.5.7 or newer for server-issued `finch upload --ref REF --path FILE` actions and private Task workbook export/offline selection parsing. To resume a Skill publication, version update or cover upload, repeat the original Skill command with the original material and recovery journal. Ready uploaded bytes still need their separate business save/submit step. Task workbook selection still needs preview, explicit merchant confirmation and the existing award-sign/confirmation flow.

The same release reports fresh Task publication gas/USDC prerequisites and safe RPC phase/method details. Successful Task confirmation clears the local recovery record; a later recover command explains that absence and directs uncertain outcomes to the original Account’s operation query, without repeating payment.

Read `identity_profile_get` for Account username onboarding after verifying the selected identity; only the Human's explicit choice authorizes keeping or changing the selected Account's saved name. The required `account:profile:write` scope is included in normal Rail 1 full-permission setup; Human OAuth needs it explicitly requested and approved. This server capability needs no new CLI version.

## Original-transaction recovery and Skill delivery contract (CLI 0.5.6)

Use CLI 0.5.6 or newer for Skill publication, version updates and delivery. Delivery uses `manifestURI` and `envelope`. Preserve your Browser recovery records and CLI journals so you can resume with the original material without repeating completed transactions. An older executable receives `SKILL_CLI_UPGRADE_REQUIRED` (HTTP 426): upgrade the executable and retry the original command. For `SKILL_DELIVERY_PLAN_REFRESH_REQUIRED` (HTTP 409), request a fresh MCP download plan for the same chain, Skill and version; no new purchase is required.

CLI 0.5.6 records original signed bytes/hash/nonce before broadcasting Agent and Task money transactions and Skill purchase/conversion. If the outcome is unknown, preserve the journal and follow the exact returned recovery command. Only the CLI may verify the original transaction and replay its same saved bytes when absent; never rebuild or re-sign a payment. Old hash-only records keep their receipt/confirmation limitations. A confirmed reverted receipt is a failed transaction, with the original hash and any allowance-cleanup status retained; do not loop through another payment. See the corresponding market reference for recovery details.

For Rail 1, keep the original Account, wallet and environment during upgrade and renewal. CLI login, native MCP authorization and a mounted `identity_actor_get` matching `finch status` remain separate checks. Installing this Skill does not upgrade the executable.
