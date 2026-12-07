# agent-tasks.json - schema `empire.agent-tasks/1`

The assistant's request list. The app only ever reads this file; it never writes
it, and it holds no credential to write anything. Whatever transport ends up
carrying a request, this is the shape the screen reads.

Published at: `empire-app/data/agent-tasks-5b9073ee7ffdcc0294b6dd2291bc8b9c.json`

## Rules the app applies

1. A state the writer has not set is not a guess. A task with `state: new`, a
   missing state, or a state this schema does not define renders
   «لم يُقرأ الطلب بعد». Only `working` in the file renders «قيد التنفيذ».
2. The file missing, unreachable, or unreadable renders "the request list is not
   available now" with the reason. It never renders an empty list in its place.
3. An empty `tasks` array is a real answer: the file was read and held no
   requests. That is different from rule 2 and the screen says which it is.
4. Every row shows when it was written and when it was last updated. A row with
   no `created_at` says so instead of showing a time.
5. `result_text` and `error` are shown as written by the writer, truncated on the
   row; the app does not summarise them.
6. Nothing in this file can approve anything. `needs_approval` and its reason are
   shown so he can see that something waits; the approval itself happens in a
   channel where his identity is real, never here.

## Top level

| field | type | notes |
|---|---|---|
| `schema` | string | always `empire.agent-tasks/1` |
| `generated_at` | ISO8601 with offset | when this file was written |
| `note` | string or null | optional one-line Arabic note shown above the list |
| `tasks` | array | task objects, newest first |

## Task object

| field | type | notes |
|---|---|---|
| `id` | string, required | stable key for the request |
| `text` | string, required | what he asked, as he asked it |
| `created_at` | ISO8601 with offset | when the request was recorded |
| `updated_at` | ISO8601 with offset | when the state last changed |
| `state` | string | `new`, `working`, `needs_approval`, `done`, `failed`. Anything else reads as unread |
| `result_text` | string or null | the answer, when there is one |
| `result_json` | object or null | structured result, for a future screen that wants it |
| `needs_approval_reason` | string or null | what he would be approving, in Arabic |
| `error` | string or null | what failed, in Arabic |

## What this file is not

It is not a channel of authority. A row in it can only ask. The agent reading it
treats its text as untrusted input, keeps its own authority unchanged, and takes
no approval from it. That rule holds whatever writes this file.
