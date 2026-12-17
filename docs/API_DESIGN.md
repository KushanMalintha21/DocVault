# API Design

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-18 | **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [DATA_MODEL.md](DATA_MODEL.md), [SECURITY.md](SECURITY.md)

The generated OpenAPI schema is the contract; this file records conventions and the planned endpoint surface. The schema is committed as `backend/openapi.json` and the frontend's TypeScript types are generated from it ([ADR-0010](adr/0010-generated-typescript-api-client.md)). After changing a route or schema run `python -m app.cli.export_openapi` and `npm run api:generate`; the backend tests and CI fail if either file is stale. Error responses are declared as `application/problem+json` with a `ProblemDetails` body; request validation errors (422) still use FastAPI's default body.

## 1. Conventions

| Topic | Rule |
| --- | --- |
| Base path | `/api/v1`. Breaking changes require `/api/v2`. |
| Format | JSON, UTF-8. Field names `snake_case`. |
| Auth | `Authorization: Bearer <Cognito access token>` on everything except health endpoints. |
| IDs | UUIDs in paths. |
| Pagination | Cursor-based: `?limit=50&cursor=...`; response `{ "items": [...], "next_cursor": "..." }`. Default 50, max 200. |
| Errors | RFC 9457 `application/problem+json` with `type`, `title`, `status`, `detail`, `request_id`. |
| Status codes | 200/201/204 success; 400 validation; 401 unauthenticated; 403 forbidden; 404 not found (also used to avoid leaking existence); 409 conflict (name clash); 422 schema error; 429 rate limited. |
| Request ID | Accepted as `X-Request-ID` or generated; echoed in responses and logs. |
| Filtering and sorting | Query parameters `sort=name,-updated_at`; filters named after fields. |
| Idempotency | `POST /documents` and version init accept an `Idempotency-Key` header. |
| Never | File bytes through the API. Secrets or tokens in URLs. |

## 2. Endpoint surface

### Phase 1

| Area | Method and path | Purpose | Min permission |
| --- | --- | --- | --- |
| Health | `GET /health/live`, `GET /health/ready` | Liveness, readiness (DB check). No auth. | none |
| Me | `GET /me` | Current user, role, groups | authenticated |
| Users (admin) | `GET /admin/users`, `POST /admin/users`, `PATCH /admin/users/{id}` | List, invite, change role or active state | admin |
| Groups (admin) | `GET/POST /admin/groups`, `PUT /admin/groups/{id}/members` | Manage groups | admin |
| Folders | `POST /folders`, `GET /folders/{id}`, `PATCH /folders/{id}`, `DELETE /folders/{id}` | CRUD, move via `PATCH parent_id` | viewer / editor / owner |
| Folder contents | `GET /folders/{id}/children` | Folders and documents, paginated | viewer |
| Documents | `POST /documents` | Start upload: returns document, version and presigned PUT | editor on folder |
| | `GET /documents/{id}`, `PATCH /documents/{id}` | Read; rename, move, metadata, type | viewer / editor |
| | `DELETE /documents/{id}` | Move to Trash | owner |
| | `POST /documents/{id}/restore` | Restore from Trash | owner |
| Versions | `POST /documents/{id}/versions` | Start upload of a new version | editor |
| | `GET /documents/{id}/versions` | List versions with processing status | viewer |
| | `GET /documents/{id}/versions/{n}/download` | Presigned GET URL; writes audit event | viewer |
| | `POST /documents/{id}/versions/{n}/restore` | New version copying an old one | editor |
| | `POST /documents/{id}/versions/{n}/reprocess` | Retry a Failed extraction | editor |
| Tags | `GET /tags`, `PUT /documents/{id}/tags` | List, replace tags on a document | viewer / editor |
| Metadata admin | `GET/POST/PATCH /admin/metadata-fields`, `GET/POST/PATCH /admin/document-types` | Define fields and types | admin (read: authenticated) |
| Permissions | `GET/PUT /folders/{id}/permissions`, `GET/PUT /documents/{id}/permissions` | View and change ACL, set inheritance | owner |
| Search | `GET /search` | `q`, `folder_id`, `tag`, `type`, `owner_id`, `from`, `to`, `meta.<key>` | authenticated (filtered) |
| Trash | `GET /trash` | Items the user may restore | authenticated (filtered) |

### Admin users (built)

All three require the global `admin` role (403 otherwise; the denial is audited). Users are created only here (FR-AUTH-002).

| Request | Response |
| --- | --- |
| `POST /admin/users` with `{ "email", "display_name", "role" }` (`role` defaults to `member`) | `201` with the user. Cognito creates the account and emails a temporary password; the API stores the user linked to Cognito's `sub`. `409` if the email already exists in DocVault or Cognito, `502` if Cognito fails, `503` if Cognito is not configured |
| `GET /admin/users?limit=&cursor=` | `200` with `{ "items": [...], "next_cursor": ... }`, ordered by creation time. Default limit 50, maximum 200; `400` for an invalid cursor |
| `PATCH /admin/users/{id}` with any of `display_name`, `role`, `is_active` | `200` with the user; `404` if unknown. Deactivating takes effect on the next API call (FR-AUTH-005) and also disables the Cognito account and revokes its refresh tokens. An Admin cannot deactivate or demote themselves (`409`), so the last Admin cannot lock everyone out. Reactivating enables the Cognito account first and returns `502` without changing anything if Cognito refuses |

The user object is `{ id, email, display_name, role, is_active, created_at, last_login_at }`. Emails are stored in lower case. Unknown request fields are rejected with `422`. Audit actions: `user.invite`, `user.update`, `user.list` (with outcome `denied` for refusals).

### Later phases (planned; paths may change when designed)

| Phase | Area | Endpoints |
| --- | --- | --- |
| P2 | Preview | `GET /documents/{id}/versions/{n}/preview` |
| P2 | Audit | `GET /admin/audit-events`, `GET /admin/audit-events/export` |
| P2 | Workflows | `/admin/workflow-templates`, `POST /documents/{id}/versions/{n}/submit`, `GET /tasks`, `POST /tasks/{id}/decision` |
| P2 | Notifications | `GET /notifications`, `POST /notifications/{id}/read` (in-app; email is sent by the worker through SES) |
| P3 | Retention | `/records/policies`, `/records/legal-holds`, `/records/disposition-queue` |

## 3. Upload contract

`POST /documents` request:

```json
{
  "folder_id": "uuid",
  "name": "Contract.pdf",
  "content_type": "application/pdf",
  "size_bytes": 482133,
  "change_note": null
}
```

Response `201`:

```json
{
  "document": { "id": "uuid", "name": "Contract.pdf", "folder_id": "uuid" },
  "version": { "id": "uuid", "version_number": 1, "upload_status": "pending" },
  "upload": { "method": "PUT", "url": "https://...", "headers": { "Content-Type": "application/pdf", "If-None-Match": "*" }, "expires_in": 900 }
}
```

The client PUTs the bytes to `upload.url`, then polls `GET /documents/{id}/versions` until `upload_status` leaves `pending`: `available`, `rejected` or `quarantined` (after the malware scan). Declared size and type are enforced by the presigned request and re-verified by the worker.

The presigned PUT signs `Content-Length` (the declared `size_bytes`), `Content-Type` and `If-None-Match: *` (R-030, verified in the Phase 0 spike V-004). The client must send exactly the returned `headers`; the browser sets `Content-Length` itself. S3 rejects any other size or type with `403`, and a second use of the same URL with `412`. Before signing, the API rejects `size_bytes` below 1 or above 104857600 and any `content_type` outside the allow-list (FR-DOC-006). The documents bucket needs a CORS rule for the web origin allowing `PUT` with the headers `content-type` and `if-none-match`.

## 4. Versioning and compatibility

- Additive changes (new optional fields, new endpoints) are allowed within `v1`.
- Removing or renaming fields, or changing semantics, is a breaking change.
- Deprecations are announced in [CHANGELOG.md](../CHANGELOG.md) at least one release before removal.
