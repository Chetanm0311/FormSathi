---
inclusion: fileMatch
fileMatchPattern: "backend/app/api/**"
---

# FormSathi API Standards

## Base URL

`/api/v1/`

## Authentication

All endpoints except `/api/v1/health` and `/api/v1/auth/**` require:
`Authorization: Bearer <jwt_token>`

## Response Envelope

```json
{
  "success": true,
  "data": { ... },
  "error": null,
  "request_id": "uuid"
}
```

## Key Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /auth/register | Register user |
| POST | /auth/login | Login, get JWT |
| GET | /services | List supported certificate services |
| GET | /services/{id} | Service details + requirements |
| POST | /chat | Conversational assistant (streams) |
| POST | /eligibility/check | Check eligibility |
| POST | /documents/upload | Upload a document |
| POST | /documents/extract | Run OCR extraction |
| POST | /documents/validate | Validate against checklist |
| GET | /documents | List user documents |
| POST | /applications | Create application |
| GET | /applications/{id} | Get application status |
| POST | /applications/{id}/draft | Generate draft |
| POST | /applications/{id}/approve | User approval |
| POST | /applications/{id}/submit | Submit (mock) |
| GET | /applications/{id}/status | Track status |

## Error Codes

- `AUTH_001` — invalid or expired token
- `DOC_001` — unsupported file type
- `DOC_002` — OCR extraction failed
- `ELIG_001` — missing required information for eligibility check
- `APP_001` — application not found
- `APP_002` — application already submitted
