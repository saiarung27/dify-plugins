# Sealgraf for Dify

**Cap what your Dify workflow can spend.** Before your workflow buys
anything — a paid API call, a tool, a service — Sealgraf checks it
against limits you set. Under your line: allowed. Above your line:
you approve it yourself first. After the purchase, the proof is sealed
into a receipt nobody can rewrite.

For anyone running a Dify workflow or agent that spends real money and
wants limits plus proof of every purchase. Sealgraf never moves
money — your existing payment tool still makes the purchase. It can
only stop a purchase that goes through the check: put the check before
every step that pays, because Sealgraf cannot stop a payment that
skips it.

**Free to start. No card. Getting your key takes about two minutes.**

**Just looking?** Install the plugin and type `demo` as the API key.
Check Permission then gives sample answers: up to $20 allowed, up to
$50 needs approval, above that denied. No account, and nothing is
sent to Sealgraf. Demo answers are marked `demo_` and are never a
permission to buy.

## Setup (install first)

1. **Install Sealgraf** in Dify (the Install button on this page).
2. **Get your free Dify key:**
   https://sealgraf.com/app/?integration=dify&source=dify_marketplace#/connect/dify/1
   Create a free account, set your spending limits, and copy the key
   it shows you. The key starts with `see_`.
3. **In Dify**, open Sealgraf → Authorizations → add a credential.
   Paste the key into **Sealgraf API Key**. Leave **Sealgraf Base URL**
   at its default. Save — a bad key fails right here, not mid-workflow. Validation uses
   Sealgraf's setup endpoint and does not create a purchase check.
4. **Try it:** download the first-check workflow,
   https://sealgraf.com/app/templates/dify-first-check.yml , import it in Dify Studio
   (Create → Import App), pick your saved Sealgraf credential in the
   Check permission node, and run it. The sample check is $1. It makes
   no payment — it only shows you the decision: allowed, denied, or
   waiting for your approval.

The sample workflow creates one real permission check and can
temporarily reserve budget; a check above your approval line creates a
pending approval. It makes no payment. A receipt is produced only
after a real completed purchase is reported.

After the first check: to guard a real purchase, import the ready-made
workflow https://sealgraf.com/app/templates/dify-guarded-purchase.yml
and put your own order address in its **Place the order** step. Or add
the tools below to your own workflow in this order — check, then buy with your payment
tool, then complete to seal the receipt. The full recipe, with the
exact nodes, is at https://sealgraf.com/integrations/dify

## Tools

- **Check Permission** — ask before a purchase. Returns one of:
  allowed, denied, or needs your approval.
- **Claim Decision Token** — after you approve a purchase that was
  waiting, claim the one-time token that lets the workflow proceed.
- **Complete Purchase** — after the purchase happens, send the proof.
  Sealgraf seals it into a receipt.
- **Get Receipt / Check Status** — read back a check's current state,
  or a sealed receipt.

## Amounts

Amounts are in cents: $1 is `100`, $42.50 is `4250`. Entering `1`
means one cent, not one dollar.

## Chaining the tools in a workflow (technical)

The fields a later node needs — `preauth_id` from `check_permission`,
`decision_token` from `claim_decision_token` — are declared in each
tool's output schema, so they appear in Dify's variable picker. One
platform behaviour matters when you wire them: **Dify does not resolve
a direct tool → tool reference to a tool's JSON fields at workflow
runtime.** A downstream node wired straight to `check_permission`'s
`preauth_id` receives the literal selector text instead of the value,
and the call fails. (Verified live in a real Dify workspace,
2026-11-11.)

Insert a **Code node** between the tools to extract the value from the
upstream node's `json` output — code-node outputs resolve normally:

```
check_permission ─► Code: extract preauth_id ─► claim_decision_token
claim_decision_token ─► Code: extract decision_token ─► complete_purchase
```

Extract ID (input variable: the check node's `json`):

```python
def main(check_json):
    item = check_json[0] if isinstance(check_json, list) and check_json else {}
    return {"preauth_id": item.get("preauth_id", "")}
```

Extract Token (input variable: the claim node's `json`):

```python
def main(claim_json):
    item = claim_json[0] if isinstance(claim_json, list) and claim_json else {}
    return {"decision_token": item.get("decision_token", "")}
```

Wire `complete_purchase`'s `preauth_id` to the first Code node's
output and its `decision_token` to the second's. Tokens must always
travel by reference like this — a hand-copied token fails the
completion (`decision token does not match`).

## Failure behaviour

Fail closed. A network error, timeout, non-2xx response, or a malformed
response makes the tool raise an error — never anything an agent could
read as permission.

## Source repository

https://github.com/saiarung27/dify-plugins/tree/sealgraf-source-v0.1.3/saiarung27/sealgraf
