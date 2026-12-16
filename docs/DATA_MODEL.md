# Data Model

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md)

Design-level model for PostgreSQL 16. The Alembic migrations become the source of truth once they exist; update this file in the same change as any migration.

## 1. Conventions

- UUID primary keys (`id`). Audit events use `bigint identity` for ordering.
- Tables are plural `snake_case`; timestamps are `timestamptz` UTC (`created_at`, `updated_at`).
- Soft delete with `deleted_at` / `deleted_by` where Trash applies.
- Enums are PostgreSQL enums or checked text columns; names below are the allowed values.
- Extensions: `ltree` (folder paths), `citext` (case-insensitive tag names), `pgcrypto` or app-side UUID generation.

## 2. Entity relationships (Phase 1)

```mermaid
erDiagram
    users ||--o{ group_members : in
    groups ||--o{ group_members : has
    folders ||--o{ folders : contains
    folders ||--o{ documents : contains
    documents ||--|{ document_versions : has
    document_versions ||--o| document_content : indexed_as
    documents }o--o{ tags : tagged
    document_types ||--o{ metadata_fields : defines
    document_types ||--o{ documents : classifies
    users ||--o{ acl_entries : granted_to
    groups ||--o{ acl_entries : granted_to
    users ||--o{ audit_events : performs
```

## 3. Tables (Phase 1)

### users

Created by migration `0001` (with the `citext` extension and the `user_role` enum). `cognito_sub` and `email` are unique. `groups` and the other tables follow with their slices.

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid pk | |
| cognito_sub | text unique | Link to Cognito identity |
| email | citext unique | |
| display_name | text | |
| role | enum | `admin`, `member`, `viewer` |
| is_active | bool | Inactive users are rejected on every call |
| created_at, last_login_at | timestamptz | |

### groups, group_members

`groups(id, name unique, description)`; `group_members(group_id, user_id)` with a composite primary key.

### folders

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid pk | |
| parent_id | uuid null fk | Null only for the single root |
| name | text | Unique per parent among non-deleted |
| path | ltree | Materialized path for ancestor and descendant queries |
| inherit_permissions | bool | False breaks inheritance (FR-ACL-003) |
| created_by | uuid fk | |
| deleted_at, deleted_by | | Trash |

### documents

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid pk | |
| folder_id | uuid fk | |
| name | text | Unique per folder among non-deleted |
| document_type_id | uuid null fk | |
| metadata | jsonb | Values keyed by `metadata_fields.key`; validated in the service layer; GIN index |
| current_version_id | uuid null fk | Latest `available` version |
| owner_id | uuid fk | |
| inherit_permissions | bool | |
| deleted_at, deleted_by | | Trash (FR-DOC-008) |

### document_versions

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid pk | |
| document_id | uuid fk | |
| version_number | int | Unique with `document_id` |
| s3_key | text | Key in documents bucket |
| original_filename, content_type, size_bytes | | |
| sha256 | text null | Set by worker at finalization (FR-DOC-007) |
| change_note | text null | |
| upload_status | enum | `pending`, `available`, `rejected` (scan failed or file invalid), `quarantined` (malware found, FR-DOC-010) |
| processing_status | enum | `queued`, `processing`, `indexed`, `failed`, `not_applicable` |
| processing_error | text null | Last failure reason |
| uploaded_by | uuid fk | |
| created_at | timestamptz | |

Immutability: once `upload_status = available`, only `processing_*` columns may change. Enforced in the service layer and by a trigger.

### document_content

| Column | Type | Notes |
| --- | --- | --- |
| version_id | uuid pk fk | One row per indexed version |
| text | text | Truncated at a configured cap |
| truncated | bool | |
| extraction_method | enum | `native`, `textract`, `plain` |
| search_vector | tsvector | GIN index; `english` configuration |

When a new version becomes current, the previous version's content row is removed so only the current version is searchable (FR-SRCH-006).

### tags, document_tags

`tags(id, name citext unique)`; `document_tags(document_id, tag_id)`.

### document_types, metadata_fields

`document_types(id, name unique)`. `metadata_fields(id, key unique, label, field_type, options jsonb, is_required, document_type_id null)`; `field_type` is `text`, `number`, `date`, `boolean`, `select`.

### acl_entries

| Column | Type | Notes |
| --- | --- | --- |
| id | uuid pk | |
| resource_type | enum | `folder`, `document` |
| resource_id | uuid | Polymorphic reference; integrity checked in service layer |
| principal_type | enum | `user`, `group` |
| principal_id | uuid | |
| permission | enum | `viewer`, `editor`, `owner` |
| granted_by, created_at | | |

Unique on (`resource_type`, `resource_id`, `principal_type`, `principal_id`).

### audit_events (append-only)

| Column | Type | Notes |
| --- | --- | --- |
| id | bigint identity pk | |
| occurred_at | timestamptz | |
| actor_id | uuid null | Null for system actions |
| actor_email | text null | Denormalized so history survives user changes; null with `actor_id` for system actions and unauthenticated requests |
| action | text | For example `document.download` |
| target_type, target_id | text null | `target_id` is text so any identifier fits |
| outcome | text | `success`, `denied`, `error` (check constraint) |
| ip | inet null, user_agent text null, request_id text | The peer address; see the backend README for the load-balancer caveat |
| details | jsonb | |

Created by migration `0002`. There is no foreign key to `users`, so history survives any change there. The application database role (`docvault_app`) has `INSERT` and `SELECT` only on this table (FR-AUD-003); the owner role runs migrations. A trigger also rejects `UPDATE`, `DELETE` and `TRUNCATE` for every role, so a later migration must replace it deliberately (for example for retention in Phase 3). The role is created by `python -m app.db.bootstrap`.

## 4. Effective permission

Order of evaluation for `authorize(user, action, resource)`:

1. Inactive user: deny.
2. Global `admin`: allow everything.
3. Find the nearest ancestor (item itself, then its folders upward via `ltree`) where `inherit_permissions = false`, or the root. Collect ACL entries for the user and the user's groups on that scope.
4. Highest explicit permission wins (`owner` > `editor` > `viewer`).
5. Global `viewer` role caps the result at `viewer`.
6. Action maps to the minimum permission: read/download = viewer; upload/edit/move/tag = editor; delete/share/change permissions = owner.

The same rule is expressed as a SQL fragment reused by search so results are filtered in the database. This is the highest-risk logic in the system; see the permission test matrix in [TESTING.md](TESTING.md).

## 5. Later phases (names reserved)

| Phase | Tables |
| --- | --- |
| P2 | `workflow_templates`, `workflow_steps`, `workflow_instances`, `workflow_tasks`, `notifications`; `document_versions.lifecycle_status` |
| P3 | `retention_policies`, `retention_assignments`, `legal_holds`, `disposition_records` |

## 6. Indexes (initial)

- `folders(path)` GIST (ltree); `folders(parent_id)`
- `documents(folder_id)`, `documents(metadata)` GIN, partial index on `deleted_at IS NULL`
- `document_versions(document_id, version_number)` unique
- `document_content(search_vector)` GIN
- `acl_entries(resource_type, resource_id)` and `(principal_type, principal_id)`
- `audit_events(occurred_at)`, `(actor_id, occurred_at)`, `(target_type, target_id)`
