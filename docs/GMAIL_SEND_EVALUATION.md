# Supervised Gmail send evaluation

## Scope

The Gmail tab opens a manually edited plain-text reply to one selected message. The review shows the sending account, recipient, subject, and body. The existing `gmail.readonly` grant supplies only the original message metadata and inbox account. A new consent requests `gmail.send` and basic OpenID email identity. The verified send address must match the inbox account. The server derives the single recipient from eligible reply headers and uses the original thread and message references. [Google Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Gmail send API](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/send)

The server keeps the reviewed reply in memory with a five-minute, single-use confirmation. The confirmation route accepts the token and the explicit confirmation flag. Editing, canceling, changing the selected email, or disconnecting invalidates a pending confirmation. The send uses one Gmail API request. A durable receipt is reserved before transmission. A definite provider rejection permits a fresh review. An uncertain outcome or unfinished receipt disables another Kira reply to the source message. Reconcile the result by checking **Sent** in Gmail. Automatic reconciliation is outside this milestone.

## Verification

The evaluation used synthetic account addresses, mocked Google consent and Gmail responses, and a temporary local database. On the Windows project environment, Python 3.12.16 passed 264 application tests and 27 research tests. Node.js 24.24.0 passed six appointment unit tests and the full Edge dashboard scenario.

| Check | Observed result |
| --- | --- |
| Consent and identity | The simulated send request used the narrow send scope with identity scopes. A different or unverified account was rejected. |
| Preview and authorization | Session and origin checks rejected unauthorized requests. Cancel, edit, disconnect, and expiration invalidated the confirmation. The request could not override the reviewed body. |
| MIME and duplicate protection | The simulated provider received one plain-text MIME reply with one recipient and the original thread metadata. Repeated confirmation produced one send call. Durable reservations blocked overlapping or repeated attempts. |
| Ambiguous outcome | Timeout, disconnect, unexpected success data, and server error produced an uncertain outcome with no automatic retry. The Edge fixture verified that changing the text did not bypass the block. |
| Edge review flow | Cancellation sent nothing. Editing preserved only the final approved wording. The dialog fit at 320 and 390 pixels. Simulated confirmation to acceptance took 56 ms in one observation. |

Live OAuth and provider delivery were deferred by the owner. No real email was sent.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
```
