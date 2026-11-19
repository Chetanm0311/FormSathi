---
inclusion: fileMatch
fileMatchPattern: "backend/app/api/**"
---
# FormSathi API standards

Base path: `/api/v1`. Interactive docs: `/docs`.

## Authentication

Send `Authorization: Bearer <jwt>`. Public routes: `/health`, `/auth/*`, and `GET /services` and
`GET /services/{service_code}` (they only expose the published rules). Everything else uses
`get_current_user`. Admin routes use `get_current_admin`, which reads the role from the database on
every request, so demoting an admin takes effect immediately.

Failures use FastAPI's default shape, `{"detail": "..."}`:

| Status | Meaning |
|---|---|
| 401 | Missing, invalid or expired token, or the user no longer exists |
| 403 | Not an admin |
| 404 | Not found. Also used for "exists but isn't yours", so ids can't be probed |
| 409 | Wrong state for the action (e.g. not ready to submit, already decided) |
| 410 | Chat session unknown or not yours. The UI starts a new conversation |
| 422 | Request body failed validation |

Responses are plain Pydantic models. There is no `{success, data}` envelope. Declare a
`response_model` on every route.

## Routes

| Area | Method and path | Purpose |
|---|---|---|
| auth | `POST /auth/register`, `POST /auth/login` | Create account, get a token |
| services | `GET /services`, `GET /services/{service_code}` | Published rules and required documents |
| chat | `POST /chat` | One conversation turn |
| chat | `GET /chat/session/current` | The user's latest saved conversation (204 if none) |
| chat | `POST /chat/upload` | Attach a document in the chat (multipart) |
| chat | `DELETE /chat/session/{id}/documents/{doc_id}` | Remove an attached document |
| chat | `POST /chat/submit` | User approval: store the application and send it to the portal adapter |
| chat | `DELETE /chat/session/{id}` | Start over |
| eligibility | `POST /eligibility/check` | Deterministic eligibility check |
| documents | `POST /documents/upload`, `/extract`, `/validate` | Upload, OCR, checklist |
| documents | `GET /documents`, `DELETE /documents/{id}`, `GET /documents/download/{filename}` | List, delete, local-dev download |
| applications | `GET /applications`, `POST /applications`, `GET /applications/{id}` | List, create, read (owner only) |
| applications | `POST /applications/{id}/draft`, `/approve`, `/submit` | Draft, user approval, submit |
| applications | `GET /applications/{id}/status` | Status, history, `is_simulated` |
| applications | `GET /applications/{id}/certificate` | Certificate PDF once approved (owner or admin) |
| admin | `GET /admin/stats`, `GET /admin/applications?status=` | Review queue |
| admin | `GET /admin/applications/{id}` | Application, documents, AI review |
| admin | `POST /admin/applications/{id}/ai-review`, `POST /admin/ai-review/pending` | Run the advisory review |
| admin | `POST /admin/applications/{id}/approve`, `/reject` | Decide (issues the certificate number on approval) |

## Rules for new endpoints

- Check ownership in the query (`WHERE user_id = current_user.id`) and answer 404 when it doesn't match.
- Keep logic in `services/` and decisions in `validation/`. Routers parse, authorise and return.
- Anything touching the government portal must be labelled simulated (`is_simulated`, `SIMULATED_*`).
- Never log or return passwords, tokens or full document text.
