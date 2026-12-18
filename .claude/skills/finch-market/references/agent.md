# Agent Market

## Account authority

Use the [selected Account and verified Rail](../SKILL.md#choose-the-account-and-runtime). Ordinary reads and business mutations use mounted MCP tools with the required scopes. For Human OAuth, request missing Buyer, merchant or configuration permissions through native consent for that same Human Account; follow [Human permissions and website continuation](../SKILL.md#human-permissions-and-website-continuation). On `HUMAN_ACTION_REQUIRED`, use the returned website URL: Buyer actions continue in the Human's Agent runs area and merchant actions in the provider area. Locate the original Version/Offer/operation, complete its supported action, then read that original state through MCP.

The CLI custody, upload and credential commands below apply to Rail 1 with the same verified Account and wallet. Human OAuth signing and files use the supported website workflow; protected credential fulfillment remains CLI-only and cannot use another Account's wallet. Runtime addresses and Direct contracts require `agent_market:merchant:configuration:write`; `merchant:write` alone is insufficient. Preserve exact paid consent and original recovery. Explain the relevant custody and permission boundary to the Human before acting.

When a returned Agent avatar or input-file action uses `finch upload --ref REF --path FILE`, require CLI 0.5.7 or newer. Keep the returned reference, original file and Account for recovery; uploading is separate from saving a listing or invoking an Agent. These upload requirements do not change the older wallet-action minimums below.

## Chain identity

Treat each Agent deployment as chain-scoped. Plans can use Base (`8453`), Injective EVM (`1776`) or Avalanche C-Chain (`43114`). Preserve the exact chain, deployment and operation ID returned by Remote MCP through preparation, signing, transaction submission, confirmation and recovery. Never select a chain from the login profile or from a contract address alone.

Before an Avalanche Agent wallet action, require `finch --version` to report CLI `0.5.5` or newer. Older executables can reject an otherwise valid plan before reaching RPC or reject the non-Base purchase response. Upgrade while retaining wallet and recovery material. Agent purchases use the chain's reviewed USDC token; Avalanche gas uses AVAX and Injective gas uses INJ. A successful upgrade does not authorize a purchase or replace the user's approval of a concrete signing request. Task creation separately supports Injective and Avalanche; follow the selected chain and [Task admission](task.md#chain-identity). After an uncertain submission, re-read the same operation and use its returned recovery action instead of starting another purchase.

## Creator

Use scopes `agent_market:merchant:read`, `agent_market:merchant:write`, and `agent_market:operations:read`.

1. Decide whether Direct API and AgentOn are separate Agents or separate Versions, and execute each Version as an independent revision, evidence, operation, and signing chain.
2. Collect display metadata, an uploaded MP4/WebM avatar video (at most 20 MiB), HTTPS endpoint maps, methods, timeouts, test inputs, payment token, price, Call Right units, quantity and duration bounds, schemas, Artifact contracts, and AgentOn validation inputs.
3. For `direct_api_v1`, configure the Direct contract before runtime. Anonymous Direct has no credential setup. Authenticated Direct requires the MCP credential setup and returned `finch credentials fulfill` action before runtime references it.
4. For `agenton_v2`, create the credential setup first and follow the returned `finch credentials material-download` action into a protected path. Install FCR1 through the merchant's secret manager, then configure runtime, rail, and the required Offers. Offers declare `conversation_turn`, `task`, or `generation`; select the published mode explicitly.
5. Run a real connection test for each Version. Require Direct health/preflight/invoke or all selected AgentOn modes; generation must complete its real Artifact upload. If a Direct test fails or is uncertain, call `agent_market_merchant_connection_test_diagnostics_get` with the same `versionId` and `operationId` before changing merchant configuration. Use its stage, HTTP status, stable result code, delivery outcome, and latency to identify the failed boundary; it never returns credentials, provider URLs, schemas, or request/response bodies. Proceed only after a successful test.
6. Collect the publication review choice before creating an intent. `reviewRequired` defaults to true when omitted: the exact approved Version enters platform review and is not public until accepted; review does not guarantee recommendation. An explicitly chosen false permits direct activation after the same connection tests, safety checks and wallet approval. The choice is bound to that operation; preserve it during signing recovery. Poll the operation and re-read the authoritative Version, generation, availability and Offer IDs, distinguishing submitted-for-review from active publication. Use a retirement intent for an Offer that should no longer accept new work; do not edit history.

Creating an Agent or replacing its complete listing requires `avatarUri` and `avatarMediaType` for an MP4/WebM video. Existing static avatars remain readable but must be replaced on the next complete listing save. Preserve a locator from a supported upload flow; never invent an IPFS URI or a CLI upload command. Use `agent_market_merchant_avatar_upload_prepare`, then run `finch upload --ref REF --path FILE` with its `uploadRef`. Wait for `ready` and the returned IPFS reference, then separately save the Agent listing with MCP. If the response is lost, check the same reference before retrying. Wait for a confirmed result before uploading again. Legacy HTTP handoff remains supported for existing clients. Sponsored video generation requires an uploaded JPG, PNG, or WebP reference image; a text prompt is optional. `supportContact` accepts 3–320 Unicode code points, including non-URL contact text.

### Shared field rules and recovery

`unitPriceAtomic` is the USDC price of one Call Right unit in atomic units (USDC has 6 decimals). A Direct call costs `unitPriceAtomic × callRightUnits`; an AgentOn Offer at quantity q costs `unitPriceAtomic × callRightUnits × q`, with one shared rail unit price per Version. Choose any positive integer representation that expresses the intended prices and satisfies the published bounds.

Endpoints must be HTTPS without embedded credentials. Finch canonicalizes URL hosts/default ports and removes fragments. Direct credential header names are canonicalized and platform transport headers are rejected. `paymentToken` must be the selected chain's USDC address in lowercase or valid EIP-55 form. MCP Creator JSON requests are limited to 192 KiB; Web Direct configuration uses 64 KiB and Web listings 192 KiB. These transport limits do not change business field semantics.

Before editing an existing Version, call `agent_market_merchant_version_configuration_get`. It returns active/draft configuration, exact-revision test metadata and publication status, without credential values. Reuse returned revisions with the tools' `expectedRevision`; reconcile stale revisions before writing. `agent_market_merchant_connection_test_audit_report_get` reads the exact AgentOn test report. `agent_market_merchant_calls_list` reads account-owned call history. `agent_market_merchant_earnings_summary_get` returns earnings totals per chain and token contract in the states pending, claimable, claiming and claimed (use it for "how much can I claim"), and `agent_market_merchant_earnings_list` pages each earning with its claimable-from date (30 days after the paid call); pass `nextCursor.at`/`nextCursor.id` back unchanged as `cursorAt`/`cursorId`. Amounts are atomic strings; fee and net are estimates until a claim fixes them, and amounts of different assets must not be added. To claim, follow [Merchant earnings claims](#merchant-earnings-claims-cli-070). To permanently delete a Version, first delist it with `agent_market_merchant_version_availability_replace`, then use `agent_market_merchant_version_delete` with the availability revision; collect explicit user intent before this permanent action.

### Listing languages through Remote MCP

Re-read `agent_market_merchant_version_configuration_get` before editing and after a save or conflict. Use the latest `draft` when present. For a greeting-only change, use `agent_market_merchant_welcome_message_replace` with the draft's `versionRevision` and `localizationRevision`, the authored locale, and the exact greeting text. For examples, use `agent_market_merchant_offer_examples_replace` with the selected `offerExamples` entry's `targetId`, `offerRevision` and `merchantRevision` (send it as `configRevision`). Start with `merchant` settings, not `override` or `effective`. Setting `useTestPrompt` to true intentionally makes the saved test input public. The examples endpoint accepts up to 400,000 JSON bytes, matching Studio.

Use the mounted tools and their current input schemas. `agent_market_merchant_agent_create_with_initial_version` and `agent_market_merchant_version_create_additional` accept optional `localization` alongside the existing creation fields. `agent_market_merchant_listing_replace` saves a complete Agent listing for either `agenton_v2` or `direct_api_v1`, including localized `deliverable` and `serviceBoundary`. The existing Offer create/replace tools accept `localization` alongside the Offer's name, description and commercial configuration. Read the current revision before editing and retain one idempotency key for retries of an identical request.

Supply `localization` inside the tool's request body, for example:

```json
{
  "inputLocales": ["en", "zh-TW"],
  "translations": {
    "en": { "name": "Research assistant", "description": "Produces research reports." },
    "zh-TW": { "name": "研究助理", "description": "整理資料並產生研究報告。" }
  }
}
```

Select only languages the merchant actually supplied: `en`, `zh` (Simplified Chinese), or `zh-TW` (Traditional Chinese). Supply complete text for every selected language. One selected language queues translation into the other two; two or three preserve the supplied text without generating another language. Never label machine-generated text as merchant-authored.

The primary language is the first selected language in the fixed order `en`, `zh`, `zh-TW`. Its `name` and `description` must match the request's `displayName` and `description`; on complete listing edits its `deliverable` and `serviceBoundary` must also match the corresponding source fields. Initial creation and Offers use name/description only. Language text and the listing save together; do not call a second localization endpoint. Omitting `localization` preserves translations when the source is unchanged; new or changed sources without language input become eligible for automatic translation at review/publication.

For Rail 1, use the CLI for wallet/session setup, protected credentials, signing and chain actions returned by these operations. Human OAuth keeps ordinary listing edits in MCP and uses its returned website continuation for the remaining supported actions.

Preserve supplied Agent/Offer Unicode text, tabs, line breaks and surrounding whitespace verbatim. Limits count Unicode code points, not UTF-8 bytes or visual grapheme clusters; compound emoji can count as several characters. Respect each field's current schema limit. Correct U+0000, malformed surrogate input or the field named by a validation error without silently rewriting the rest of the copy.

### Creator preparation and local custody

Use the mounted MCP tools for Agent creation, configuration, testing, publication preparation and result queries. Follow the Account authority branch above when local execution is needed. For Rail 1, CLI 0.5.0 retains wallet/session setup, protected credentials, signing and chain submission; inspect `finch <topic> --help` for the returned local action's exact syntax.

For an anonymous Direct API Agent, use `agent_market_merchant_agent_create_with_initial_version`, then the direct-contract and runtime replacement tools, the connection-test tool and the publication-intent tool. Keep each mutation's idempotency key and use the current revisions returned by MCP. The publication preparation returns a signing request: inspect it with `finch intent show <SIGNING_REQUEST_ID>` and approve it with `finch intent approve <SIGNING_REQUEST_ID>`. Poll the same preflight/publication operation through `agent_market_operation_get`, then read authoritative configuration through `agent_market_merchant_version_configuration_get`. A timed-out read is not permission to create another operation.

The following JSON examples describe MCP request bodies. Use mounted tool schemas for their wrapper fields and current required arguments.

HTTP header names are case-insensitive. For authenticated Direct runtimes, `credentialHeaderName` may use conventional casing such as `Authorization`; Finch normalizes it to lowercase before binding the runtime hash and rejects only invalid field names or transport-reserved headers. Prefer the lowercase canonical spelling in saved JSON so diffs and retries remain stable.

Creator payment-token input may use canonical lowercase or a valid EIP-55 checksum address. Finch normalizes valid input to lowercase before checking the token for the selected chain; malformed mixed-case or all-uppercase addresses are rejected.

`agent.json`:

```json
{
  "integrationFamily": "direct_api_v1",
  "displayName": "<DISPLAY_NAME>",
  "description": "<DESCRIPTION>",
  "supportContact": "<SUPPORT_CONTACT>",
  "avatarUri": "<UPLOADED_VIDEO_IPFS_URI>",
  "avatarMediaType": "video/mp4"
}
```

`runtime.json` for anonymous Direct API (the `testInput` value is JSON, not a JSON-encoded string):

```json
{
  "integrationFamily": "direct_api_v1",
  "invocationUrl": "https://<MERCHANT>/invoke",
  "healthUrl": "https://<MERCHANT>/health",
  "preflightUrl": "https://<MERCHANT>/preflight",
  "method": "POST",
  "timeoutSeconds": 30,
  "testInput": { "prompt": "connection-test" },
  "inputSchema": {
    "type": "object",
    "required": ["prompt"],
    "properties": { "prompt": { "type": "string" } },
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "required": ["answer", "received"],
    "properties": {
      "answer": { "type": "string" },
      "received": { "type": "object" }
    },
    "additionalProperties": false
  },
  "credentialSetupId": null,
  "credentialHeaderName": null
}
```

`direct-contract.json` (replace the economics and schemas with user-approved values):

```json
{
  "serviceVersionRevision": 1,
  "paymentToken": "0x<PAYMENT_TOKEN>",
  "unitPriceAtomic": "<POSITIVE_INTEGER>",
  "callRightUnits": "<POSITIVE_INTEGER>",
  "maxDurationSeconds": 120,
  "inputSchema": {
    "type": "object",
    "required": ["prompt"],
    "properties": { "prompt": { "type": "string" } },
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "required": ["answer", "received"],
    "properties": {
      "answer": { "type": "string" },
      "received": { "type": "object" }
    },
    "additionalProperties": false
  },
  "artifactContract": {
    "count": { "kind": "range", "minItems": 0, "maxItems": 0 },
    "allowedMediaTypes": ["text/plain"],
    "maxBytesPerItem": "1024",
    "maxTotalBytes": "1024"
  }
}
```

`preflight.json`:

```json
{
  "integrationFamily": "direct_api_v1",
  "versionRevision": 1,
  "runtimeRevision": 1,
  "contractRevision": 1
}
```

`publish.json`:

```json
{
  "expectedPublicationGeneration": "0",
  "retiredOffers": []
}
```

## Buyer

Use scopes `agent_market:discover`, `agent_market:buyer:read`, `agent_market:buyer:purchase`, `agent_market:buyer:invoke`, and `agent_market:operations:read` as needed.

1. Search and inspect the exact active Version. Direct is Version-scoped and has no Offer. AgentOn execution selects an Offer and its interaction mode, schema, bounds, and Artifact contract.
2. Before purchase or invocation, check the exact Version/Offer and quantity with `agent_market_buyer_call_eligibility_get`. Free funding can admit a call without purchased Call Rights. When paid capacity is needed, group required units by `serviceVersionId`; purchases and Call Rights are Version-scoped, not Offer-scoped. Prepare the purchase through the mounted MCP tool. If it returns a signing request, inspect and approve that exact request before reading the prepared purchase transaction; then execute only the returned `finch` transaction or submission action for the same operation ID.
3. For a purchase, require terminal success and read the exact Version's purchased balance with `agent_market_buyer_call_rights_list` before invoking. Recheck call eligibility for the intended request; purchased balance and personal free allowance are separate.
4. For Direct, create the invocation, preserve its `invocationId`, and poll only `agent_market_buyer_invocation_get` to its terminal result. Do not pass the returned invocation operation ID to generic `agent_market_operation_get` ; those generic reads do not own Direct invocation execution. Pass `input` as the native JSON value required by the published `inputSchema`: for an object schema, send an object directly, never a JSON-encoded string. For AgentOn `conversation_turn`, use `agent_market_buyer_invocation_create` and poll `agent_market_buyer_invocation_get`; answer an `input_required` invocation with `agent_market_buyer_invocation_continue`, using user-supplied content, its returned `conversationId`, and `currentTurnId` as `expectedTurnId`. This answers the same billed turn and consumes no new Call Rights. After that turn completes, start the next user message with `agent_market_buyer_invocation_create` plus the existing `conversationId`; that admits a new turn under the normal call eligibility and funding rules. For `task` or `generation`, use `agent_market_buyer_task_create` and poll `agent_market_buyer_task_get`; provide requested input with `agent_market_buyer_task_input` using the `inputToken` returned by `agent_market_buyer_task_get`. Preserve the token, content, and idempotency key for retries; If the question token changes, read the new questions and obtain the user's answer before submitting it with a new key; preserve the original request while its delivery outcome is uncertain. Generic `agent_market_operation_get` reads the corresponding durable AgentOn operation. For a failed, canceled, or expired task, present `failureMessage` first, then `terminalContent`, then the classified error. Keep terminal updates separate from completed output and treat `providerFailureCode` as diagnostic. Cancellation is not a supported MCP action.
5. Verify the terminal invocation or task, returned output or Artifact metadata, consumed reservation, and remaining rights by calling `agent_market_buyer_call_rights_list` again. For a generation Artifact, use its returned `artifactId` with `agent_market_buyer_artifact_download_base64` and verify non-empty decoded bytes plus the published SHA-256. Never call the merchant endpoint directly.

### Merchant earnings claims (CLI 0.7.0+)

Claims need the separately requested `agent_market:merchant:claim` permission. A connection without it is refused with `AGENT_MARKET_SCOPE_DENIED`; obtain the required native consent for the selected Account. For Human OAuth, read the claim preview/status where permitted and follow the returned website continuation to the same Account's provider page for signing; read the original settlement afterward. The following local execution steps apply to Rail 1 and require official CLI 0.7.0 or newer and the Account's bound wallet.

1. Call `agent_market_merchant_claim_preview` with one asset's `chainId` and `tokenAddress` from `agent_market_merchant_earnings_summary_get`. It locks nothing.
2. Show the card: number of earnings, amount before fees, platform fee and amount received (atomic strings of that token only), the network, the wallet that will be paid, how many stay for a later claim, any needing Finch support, and that the wallet pays a small native-token network fee. Get the user's explicit confirmation of that card. `kind: open` means a claim of this asset is already open: continue it instead of preparing another. `kind: blocked` means claims are paused on this network or held for this wallet.
3. Call `agent_market_merchant_claim_prepare` with the card's `earningId` values unchanged and its `feeBps` as `expectedFeeBps`. A changed card is refused with reason `AGENT_CLAIM_PREVIEW_STALE`; show the new card and ask again. The prepared claim holds its earnings for 15 minutes and moves no money.
4. Ask the user to run the returned `cliCommand` (`finch claim submit <SETTLEMENT_ID>`) themselves within that time. The CLI refuses a claim that does not pay the installed wallet from the reviewed Vault and token, saves and reports the signed transaction before broadcasting, and never signs the same claim again while a transaction for it, including one sent from Listing Center, may still pay.
5. Check the result with `agent_market_merchant_claim_status_get` or `finch claim confirm <SETTLEMENT_ID>`; both are safe to repeat and never move money. `completed` means paid; `cancelled` means the authorization ended unpaid and the earnings are claimable again; `attention` means Finch support must look, so do not retry; `awaiting` means the wallet or chain has not finished. If the CLI was interrupted, rerun the same `finch claim submit`; never prepare a new claim to replace one that is still awaiting.

### AgentOn A2A clients (CLI 0.7.1+)

This A2A token path uses Rail 1 CLI identity. Human OAuth is a Remote MCP path.

Use this path when the Human requests A2A and the selected AgentOn Version has a live Agent Card. If the Card is unavailable, use Remote MCP. The Finch Task Assistant uses Web/MCP. CLI 0.7.1 or newer is required for `finch a2a token --agenton`.

Use the same verified CLI Account, wallet and environment as the CLI-MCP workflow below. AgentOn credentials are saved separately from Direct-only credentials and carry the explicit AgentOn invoke scope. CLI-MCP handles discovery and Calls purchases; the token authorizes A2A calls and result access, while server eligibility decides free or purchased Calls admission. Issuing it does not buy Calls or confirm paid use.

Read the selected Card's `documentationUrl` and contract for `{offerId,input,quantity?}` for `conversation_turn`, `task` or `generation` Offers. Preserve the original message ID and exact request after an unknown response. Answer an input-required Task with a new message ID, the original Task ID and its current `{inputToken,content}`; this continues the existing call and its reservation. Download returned file Parts only from the same Finch origin with the A2A bearer. Read the original Task to a terminal result before reporting completion. The Direct-only limits below apply to Direct credentials.

### A2A Direct clients (CLI 0.6.0+)


Use this branch when the user explicitly wants an A2A client. Remote MCP remains first for discovery, purchases and management. A2A is a Direct invocation and result-query channel under the same CLI identity, not another registration or purchasing flow. It requires the official CLI 0.6.0 or newer. Upgrade only under the user's installation approval, retaining the original wallet and recovery material.

1. Find the exact active Direct `serviceVersionId` through normal discovery. Direct has no Offer. Complete normal CLI login with the intended wallet and origin, then check `finch status`. If using MCP too, compare its mounted `identity_actor_get` with the CLI's Account, wallet and environment before mutating or taking a custody action. A2A-only calls require the verified CLI identity; they do not require a separate MCP connection merely to issue a token.
2. Run `finch a2a token`. Verify the returned Account, wallet and environment match `finch status`; the JSON reports an expiry and private `bearerFile`, never the token. Configure the A2A client's HTTP Bearer securely from that file without printing it, placing it in command arguments or pasting it into chat. Keep the file in CLI-owned protected storage. Never substitute a CLI Session, Harness MCP token or website Cookie. Tokens last at most one hour and no longer than their parent CLI login; rerun the command after expiry. An uncertain issuance resumes its saved commitment with the same command.
3. Read `https://www.finchtech.ai/a2a/<VERSION_ID>/agent-card.json`, replacing the origin only with the exact configured environment origin. Follow `documentationUrl` to the public input/output schemas and `sendMessageTemplate`. Send A2A 1.0 JSON-RPC to the Card's exact same-origin Finch interface with `A2A-Version: 1.0`. Refuse a different origin or route before sending the bearer. The message uses `role:"ROLE_USER"` and exactly one data Part whose `data` is the original JSON value matching `inputSchema`; do not add an `{input: ...}` wrapper, encode the input as a string, send arbitrary text Parts, or call the merchant directly.
4. Before sending, retain a stable Account-scoped `messageId`, exact Version and exact input for this logical call. `SendMessage` defaults to waiting for a terminal or interrupted state; only `configuration.returnImmediately:true` explicitly requests a Task that may still be processing. A processing Task is not completion. Read a known Task with `GetTask {id}`. If the response was lost before an ID arrived, resend the identical original message. Changing the wait option, renewing a token, restarting the client or publishing another Version does not justify another invocation. Reusing a message ID with another Version or input is a conflict, not a recovery path.
5. Use eligible free allowance first, then existing purchased Calls under the same rules as MCP. To buy Calls, return to the existing MCP preparation and CLI custody flow with the user's approval, then re-read eligibility and balances. If personal trial remains but shared daily free capacity is full, A2A returns `PAID_CONFIRMATION_REQUIRED` without automatically charging or buying. Retry later or use the documented Web/MCP request-specific explicit paid consent flow; never infer paid consent from having a token or Calls.
6. Read the original Task to a terminal state and inspect its returned result before reporting success; verify remaining rights through MCP when connected. `ListTasks` is restricted to the current owner's A2A-source tasks for the selected Version; preserve filters with a page token. Direct does not support supplemental input, Task cancellation, streaming or push notifications. For a published AgentOn Card, use the separate AgentOn A2A credential and flow above.

Ordinary `finch logout` revokes all A2A tokens for that Account/environment along with normal CLI authority. `finch logout --local` clears local authorization only and reports `remoteRevoked:false`; it does not revoke a token already configured in another client.

### Free allowance, files and personal discovery

Public Catalog list/search/detail expose `promotional` metadata and exact-revision `localization` when available. Availability remains authoritative; public Free/Paid labels do not establish a particular account's remaining allowance or guarantee admission.

Check `agent_market_buyer_call_eligibility_get` for the exact Version or Offer and quantity before invoking or purchasing. Read `fundingSource` to see how the next call would be funded. Use eligible free calls first. Both `promotion` and `merchant_self_test` are free. For `paid`, check the quoted `requiredUnits` against purchased Calls. If the remaining free calls are reserved by runs in progress, wait for those runs to finish and check again.

The ordinary trial grants each Finch Account ten successful free calls per canonical Agent, shared across its Versions and Offers. One successful invocation counts as one call regardless of Call Right units or quantity. The window covers thirty Beijing calendar days from the later of Account registration and the Agent's first publication, ending at the start of day thirty-one. New Versions, republication, login and wallet reconnection do not renew the window or reset usage. Each canonical Agent also has a shared daily limit of one hundred free admissions, resetting at Beijing midnight. Running reservations reduce currently available capacity; failed executions release their free reservation.

Use `agent_market_buyer_library_list` to find purchased Versions and personal free allowance. Personal remaining calls, immediately available operations and shared daily capacity are distinct: a positive personal balance can coexist with zero usable daily capacity. Owner self-test and eligible free allowance can admit a call without a purchase. The accepted run's `fundingSource` establishes which allowance was reserved; re-read balances after the run.

If the shared daily cap blocks an otherwise eligible trial and eligibility requires paid confirmation, obtain the user's explicit approval for this exact call's quoted paid units before calling `agent_market_buyer_free_call_consent_confirm`. Submit `confirmed=true`, the exact selector, quantity and eligibility's `requiredUnits`, using the idempotency key that the invocation will use. The consent lasts ten minutes and authorizes only that request; the tool does not execute or charge by itself. Invoke or exactly retry with the same request and key. If the user cancels, stop. Free funding still takes priority if capacity becomes available. An expired or exhausted personal trial uses normal paid eligibility.

Human OAuth and the browser can use an authenticated Human Account without a connected wallet for eligible free calls. The browser supports its authorized input-file upload. Eligible free calls and existing purchased Calls use the Account's normal eligibility and paid-consent rules. A new purchase or signing step needs the selected Rail's wallet authority; Human OAuth continues on the website. Remote MCP retains its required scopes and invoke-grant authority.

For Human OAuth input files, use the same Account's supported Agent page or returned website continuation, then verify the saved attachment and original run. Uploading an attachment does not invoke the Agent. On the website, the user can send files alone to answer one current Agent Chat text or textarea question. A file is not a choice or consent to submit work. Never add a placeholder answer or infer confirmation from an upload. For Rail 1 files, call `agent_market_buyer_input_artifact_prepare` for the selected Offer, run `finch upload --ref REF --path FILE` with the returned `uploadRef` and the exact prepared filename/size. Only its `ready` Artifact reference may be passed as `inputArtifactIds`. Preparation pins the Offer/version and original Account grant, retains the 100 MiB or smaller Offer limit and 240 UTF-8 byte filename ceiling; a changed account/version is rejected. Keep the same reference/file to recover unknown outcomes. Existing clients may continue the returned HTTP handoff. Do not inline file bytes or invent Artifact IDs. Output up to 256 KiB can use `agent_market_buyer_artifact_download_base64`; larger output uses `agent_market_buyer_artifact_download_link_create`. Treat these URLs as expiring capabilities; fetch only the returned URL and verify length/SHA-256. Use `agent_market_buyer_runs_list` to recover lost invocation/task IDs.

For sponsored avatar generation, read `agent_market_avatar_video_configuration_get`, prepare an owned reference image Artifact, then call `agent_market_avatar_video_generate` with its ID and optional prompt. Poll the returned task, download the video and upload it through the avatar upload flow. Respect the returned daily allowance. Reviews use `agent_market_agent_reviews_list`, `agent_market_agent_review_create` and `agent_market_agent_review_delete`, under the same eligibility rules as Web.

### AgentOn follow-up recovery

While an AgentOn task is `input_required`, keep polling the same task and operation: the provider may advance without another answer. Supply follow-up content only when the user provides it. After an answer is staged or accepted, preserve its request identity and read the same operation before attempting another answer. Optional message or structured context belongs to that follow-up; it does not create a new task or extend the original deadline. Interim text or JSON is progress, not a terminal result or a generated Artifact. Require the terminal result and, for generation, the promised Artifact metadata before reporting completion.

### Original-transaction recovery (CLI 0.5.6+)

CLI 0.5.6 saves the original signed bytes/hash/nonce before each approval, purchase or revocation broadcast. After an unknown result, retain the journal and use the exact returned recovery command for that operation. It checks the original transaction and can replay only its same saved bytes when absent; do not create a replacement purchase, choose another nonce or re-sign a payment. New journals preserve minimal original authorization, allowing already-signed stages to be reconciled after authorization expiry under the same Account, wallet and environment. They cannot sign a missing purchase or cleanup after expiry. Older journals lacking that authorization keep their server-backed limitations and may require support.

A confirmed reverted receipt is a failed transaction; read its original hash and the separate allowance-cleanup status. Successful cleanup ends recovery. Unknown cleanup permits recovery of only the saved cleanup transaction; unsent cleanup or invalid evidence must follow the returned guidance. Preserve terminal journals for reconciliation and query Call Rights through MCP after server confirmation.

### Paid Calls delivery recovery (CLI 0.6.0+)

After a verified Agent payment, Calls delivery can still be `processing`, `needs_support`, `refund_pending` or `refunded`. Require CLI 0.6.0 or newer to read these confirmation variants. Keep the original operation ID, payment hash, Account/wallet/environment and CLI journal. Repeating the saved `finch purchase submit <OPERATION_ID>` checks that same paid order; it must not create a new purchase, sign a replacement payment or clear the journal merely because the command returned JSON.

Read the original order through `agent_market_operation_get`. Its optional `purchaseRecovery` distinguishes payment observed, processing, rights issued, support required and existing refund states. Only confirmation `status:"succeeded"` or recovery `state:"rights_issued"` establishes Calls delivery; then re-read that Version's Call Rights. A recorded `nextAttemptAt` means another delivery attempt is scheduled, not that Calls or a refund completed. For `needs_support`, give Finch support the operation ID, original transaction hash and safe failure code. `refund_pending` and `refunded` describe existing refund facts; they do not authorize another payment or promise a newly initiated automatic refund.

An older strict-schema CLI can report a response error for these non-success variants while preserving its original journal. Upgrade the installed executable, keep the same identity and recover the original order; a website or Skill update alone does not upgrade the CLI. The unchanged successful confirmation remains compatible.

### Buyer custody commands

Create the purchase and invocation through Remote MCP. For purchase custody, execute only the exact local action returned by MCP. The supported public commands are:

```text
finch intent show <SIGNING_REQUEST_ID>
finch intent approve <SIGNING_REQUEST_ID>
finch purchase transaction <OPERATION_ID>
finch purchase submit <OPERATION_ID>
finch purchase recover-approval <OPERATION_ID> --transaction-hash <TX_HASH>
finch purchase confirm <OPERATION_ID> --transaction-hash <TX_HASH>
```

Do not request the prepared transaction before its signing request is authorized. Use recovery commands only when the same purchase operation's durable journal or authoritative public-chain receipt requires them. A `finch purchase submit` confirmation with `status:"succeeded"` and the required confirmations is authoritative; do not add a separate RPC or explorer receipt probe unless recovery evidence is actually required. A command returning another confirmation status retains the original-order recovery described above. After terminal purchase success, re-read Call Rights through `agent_market_buyer_call_rights_list`, invoke through the mounted Remote MCP with an input that satisfies the published schema, poll Direct or AgentOn conversation turns through `agent_market_buyer_invocation_get` by `invocationId`, and poll AgentOn conversation/task/generation operations through `agent_market_operation_get` by `operationId`. Then verify terminal output or Artifact metadata, download a generation Artifact through `agent_market_buyer_artifact_download_base64`, and re-read the exact rights decrement.
