# Phase 0 Verification Spike

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-17 | **Related:** [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md), [ROADMAP.md](ROADMAP.md), [INFRASTRUCTURE.md](INFRASTRUCTURE.md), [adr/0005-direct-s3-upload-and-sqs-worker.md](adr/0005-direct-s3-upload-and-sqs-worker.md), [adr/0007-cost-constrained-deployment-profile.md](adr/0007-cost-constrained-deployment-profile.md)

Step-by-step checklist for V-001 to V-005 in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md). These facts were assumed, not verified, and the region, the upload design and the budget depend on them. Do this before writing production Terraform. Nothing here needs code from the repo, and the whole spike should cost well under a dollar.

Always check the current AWS documentation and console. This file says what to verify and how, not what the answer is.

## 0. Setup (once)

- [ ] AWS CLI v2 installed and signed in with an SSO profile; set `AWS_REGION=ap-south-1` for every command. Confirm with `aws sts get-caller-identity`.
- [ ] **Create the budget first:** AWS Budgets, monthly cost budget of 100 USD, email alerts at 80% and 100% (also required by [ADR-0007](adr/0007-cost-constrained-deployment-profile.md)). Answer **OQ-019** at the same time: is $100 the total across all environments?
- [ ] Use throwaway resources named `docvault-spike-<random>` and tag them `project=docvault`, `environment=spike`. Use no real documents: only a sample PDF you create, a sample scanned image, and the EICAR test string.
- [ ] Keep a cleanup list as you go. Delete everything at the end (section 6) and look at Cost Explorer the next day.

Order: start **V-003 first** (approval takes days), then V-001, V-002, V-004, and finish with V-005 once the others are known.

## 1. V-003: SES production access (start now)

Why: email notifications in Phase 2 need SES out of the sandbox.

- [ ] In the SES console (region `ap-south-1`), open the account dashboard and note whether the account is in the sandbox.
- [ ] Decide the sending identity. You need a domain you control (or a verified address for early tests). If no domain exists yet, record that as a blocker; Route 53 and ACM also need one.
- [ ] Verify the identity (add the DKIM CNAME records to DNS) and confirm its status is verified.
- [ ] Choose **Request production access**. Mail type: transactional. Fill in the use case honestly, for example: internal document management system for one organization (under 100 users); emails are workflow task and notification messages to staff only; no marketing; recipients are existing users created by an administrator; bounces and complaints are monitored and addresses that bounce are suppressed. Expected volume: a few hundred a month.
- [ ] Record the request date and case number. Result: approved / denied / pending, with the sending quota.

Fallback if denied or slow: Phase 2 ships with in-app notifications only until approved (already in the plan).

## 2. V-001: Textract in `ap-south-1`

Why: OCR design (ADR-0004) and the 100 MB upload limit (R-015).

- [ ] In the AWS docs "Amazon Textract endpoints and quotas", confirm `ap-south-1` is listed, and write down: supported formats, maximum file size and page count for the **asynchronous** API (S3 input), and the sync limits.
- [ ] Make a small test bucket in `ap-south-1`, upload a 1 to 3 page sample PDF containing text, and a scanned-looking PNG or JPG.
- [ ] Run `aws textract start-document-text-detection --document-location '{"S3Object":{"Bucket":"<bucket>","Name":"<key>"}}'`, then poll `aws textract get-document-text-detection --job-id <id>` until it reports `SUCCEEDED`. Check the extracted text.
- [ ] Compare the documented async limits with our 100 MB file limit: note any gap (for example a page or size cap lower than 100 MB). That is expected to need a worker rule such as "skip OCR above N pages and mark processing as failed with a reason".
- [ ] Record the approximate price per page for the detection API in this region.

Fail: the region is not supported. Then choose `ap-southeast-1`, or call Textract cross-region for OCR only, and supersede the region decision (R-011). Raise it before any Terraform is written.

## 3. V-002: GuardDuty Malware Protection for S3 in `ap-south-1`

Why: every upload is scanned before it becomes available (FR-DOC-010, ADR-0005), and the worker's design depends on the scan-result event.

- [ ] In the docs, confirm the feature is available in `ap-south-1`, and write down the object size limit and the supported behaviour for large or archive files.
- [ ] Create a test bucket with a protection plan: GuardDuty console, Malware Protection for S3, create a plan for that bucket (let it create its service role). Note what tag or status it sets on scanned objects.
- [ ] Upload a harmless file, then the standard **EICAR test file** (a plain text string from eicar.org; never real malware).
- [ ] Capture the scan-result events: create an EventBridge rule on the default bus matching the GuardDuty malware scan result events and send them to a temporary SQS queue (or an SNS email). Copy the **full JSON of a clean result and an infected result** into this file under "Results" (remove account IDs).
- [ ] Note how long a scan takes for a small file, and what the event looks like for an unsupported or failed scan (try an object above the size limit if cheap to do).
- [ ] Note the price (per GB scanned, per object).

Fail: not available or the event is unusable. Fall back to ClamAV in the worker and supersede the relevant parts of ADR-0005. The ARCHITECTURE upload flow changes, so raise it before building the upload pipeline.

## 4. V-004: Presigned POST versus PUT

Why: decides how the API enforces the 100 MB limit and the content type (API_DESIGN section 3).

Use a throwaway bucket and a short Python script with `boto3` (run locally, not committed).

- [ ] **PUT:** `generate_presigned_url("put_object", Params={"Bucket": b, "Key": k, "ContentType": "application/pdf", "ContentLength": 1000})`. Upload exactly 1000 bytes with the same headers: expect success. Upload 2000 bytes, and upload with a different content type: expect S3 to reject both. Record the exact errors.
- [ ] **POST:** `generate_presigned_post(b, k, Conditions=[["content-length-range", 1, 104857600], {"Content-Type": "application/pdf"}])`. Upload a valid file, an empty file, a file just over the limit (use a smaller range for the test), and a wrong content type: record which are rejected.
- [ ] Check what the browser needs: S3 bucket CORS for the web origin (PUT versus POST form upload) and whether `fetch` with a `FormData` body works for POST.
- [ ] Decide: PUT enforces the declared size exactly (the API signs the size the client declared, and the worker re-checks); POST enforces a range. Pick one and record why. If POST, update [API_DESIGN.md](API_DESIGN.md) section 3 (the response gains a `fields` object).

## 5. V-005: Monthly cost estimate

Why: ADR-0007 is Proposed; the budget is about $100 in total and the unverified estimate was $70 to $110.

- [ ] Open the AWS Pricing Calculator and add one line per item below for `ap-south-1`, using the assumptions listed. Record each monthly figure in the table.

| Item | Assumption | Monthly USD |
| --- | --- | --- |
| ALB | 1 load balancer, low traffic | 23.29 |
| Fargate API | 1 task, smallest practical size, always on | 18.93 |
| Fargate Spot worker | Mostly idle, a few hours a month | 1.04 |
| RDS PostgreSQL 16 | Smallest burstable instance, single-AZ, 20 GB storage, 7-day backups | 17.95 |
| Public IPv4 addresses | ALB subnets plus task addresses, count them | 11.15 |
| S3 documents | Estimate GB (for example 100 GB), requests low | 2.54 |
| S3 web bucket and CloudFront | Small SPA, low traffic | 1.00 |
| GuardDuty Malware Protection | GB scanned per month | 1.55 |
| Textract | Pages per month needing OCR (for example 2,000) | 3.00 |
| Cognito | Under 100 users | 0.00 |
| Route 53 and ACM | One hosted zone | 0.50 |
| KMS, SSM, ECR | A few keys, standard parameters, small images | 2.60 |
| CloudWatch Logs and alarms | 14-day retention, a handful of alarms | 2.37 |
| CloudTrail | One management-events trail | 0.10 |
| SES | A few hundred emails | 0.06 |
| Data transfer out (added) | 30 GB a month of downloads and API responses, not relying on the free 100 GB | 3.28 |
| Staging on demand (added) | 24 hours a month | 2.34 |
| **Total** | | **91.70** |

- [ ] Add 10 to 15 percent headroom. Compare with $100.
- [ ] If over budget: list what to drop first (smaller instances, fewer alarms, staging only on demand) or raise OQ-019 with these numbers before any infrastructure is built.
- [ ] Mention the free tier only if the account is within its first 12 months; the long-term estimate must not rely on it.

## 6. Clean up

- [ ] Delete the test buckets (empty them first), the GuardDuty protection plan and its role, the EventBridge rule, the temporary queue or topic, and any SES test identities you do not need.
- [ ] Next day, check Cost Explorer for anything from the `environment=spike` tag.

## 7. Record the results

For each check, add a line below, then update the other documents.

- [ ] **Results** (this file): date, region, outcome, and the sample events from V-002.
- [ ] [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md): move each verified V-row to the Resolved table with the date (new R-numbers, never reused); put any failed one back as an open question with its fallback.
- [ ] Promote [ADR-0005](adr/0005-direct-s3-upload-and-sqs-worker.md) and [ADR-0007](adr/0007-cost-constrained-deployment-profile.md) to Accepted, or supersede them with a new ADR.
- [ ] Update [ARCHITECTURE.md](ARCHITECTURE.md) (scan event format), [API_DESIGN.md](API_DESIGN.md) (PUT or POST), [INFRASTRUCTURE.md](INFRASTRUCTURE.md) (cost) and [CHANGELOG.md](../CHANGELOG.md).

## Results

| Check | Date | Outcome | Notes |
| --- | --- | --- | --- |
| V-001 Textract | 2026-12-17 | Pass | Async job on a 1-page PDF in `ap-south-1` succeeded with 99.7 to 100% confidence. Limits from the AWS docs: PDF and TIFF 500 MB and 3,000 pages (async); JPEG and PNG 10 MB; sync is 1 page and 10 MB. GIF is not supported. Price found: $1.50 per 1,000 pages for Detect Document Text (US West (Oregon); the Mumbai price was not shown on the pricing page; the price list later confirmed $1.50 per 1,000 pages in Mumbai, see V-005); free tier for new accounts is 1,000 pages a month for 3 months |
| V-002 GuardDuty Malware Protection | 2026-12-17 | Pass (limits checked in V-002b) | A plan on a test bucket in `ap-south-1` went ACTIVE. Clean file: `NO_THREATS_FOUND`; EICAR: `THREATS_FOUND` (engine BITDEFENDER). Both events arrived about 1 second after upload and the objects were tagged `GuardDutyMalwareScanStatus`. Price from the pricing page: US East (N. Virginia) $0.09 per GB scanned and about $0.215 per 1,000 objects; free tier 1,000 requests and 1 GB a month; the Mumbai price was not shown there; the price list later gave $0.1125 per GB and $0.000271 per request for Mumbai, see V-005. Not tested: unsupported, failed or oversized objects (documented, not observed: see V-002b) |
| V-002b GuardDuty limits | 2026-12-17 | Pass: no change to the 100 MB cap or the design | Read from the AWS documentation, not tested with real objects. Maximum object size 100 GB (not adjustable), 100,000 extracted files, 100 nesting levels. Objects over a limit, password-protected files and archives with extreme compression get result `UNSUPPORTED` with a reason in `statusReasons`. New question OQ-021: password-protected uploads (R-032). Details below |
| V-003 SES production access | 2026-12-17 | Blocked: no domain (OQ-022) | Checked in `ap-south-1`: the account is in the SES sandbox (200 emails per 24 hours, 1 per second, sending enabled, health `HEALTHY`), has no verified identities, and has no Route 53 hosted zone or registered domain. No identity was created and no production-access request was submitted. When a domain exists: create the domain identity, add the DKIM records, wait for `VERIFIED`, then request production access with the use case in section 1 |
| V-004 Presigned PUT versus POST | 2026-12-16 | Pass: use presigned PUT (R-030) | Both enforce size and type in `ap-south-1`. A PUT with signed `Content-Length` and `Content-Type` accepts only that exact size and type (anything else is `403 SignatureDoesNotMatch`); a POST with `content-length-range` and a `Content-Type` condition rejects empty, oversized and wrong-type uploads with readable errors. PUT chosen: exact size, no API contract change, plain `fetch`, and `If-None-Match: *` blocks overwrites through a replayed URL. Browser uploads need a bucket CORS rule either way. Details below |
| V-005 Cost estimate | 2026-12-17 | Done: $91.70 a month, $101 to $105 with headroom (OQ-020 open) | Built from the public AWS price lists for `ap-south-1` (R-031). Right at the $100 budget once 10 to 15 percent headroom is added, so ADR-0007 stays Proposed until OQ-020 is answered. Details below |
| OQ-019 Budget is the total | 2026-12-17 | Yes | Whole account; no resources from the earlier project. Budget `docvault-monthly` created |

### V-002 sample events (account ID and event ID removed)

Both arrive on the default event bus with `source` `aws.guardduty` and `detail-type` `GuardDuty Malware Protection Object Scan Result`.

```json
{
  "version": "0",
  "detail-type": "GuardDuty Malware Protection Object Scan Result",
  "source": "aws.guardduty",
  "time": "2026-12-16T17:41:58Z",
  "region": "ap-south-1",
  "resources": ["arn:aws:guardduty:ap-south-1:<ACCOUNT_ID>:malware-protection-plan/<plan-id>"],
  "detail": {
    "schemaVersion": "1.0",
    "scanStatus": "COMPLETED",
    "resourceType": "S3_OBJECT",
    "s3ObjectDetails": {
      "bucketName": "<bucket>",
      "objectKey": "eicar.txt",
      "eTag": "44d88612fea8a8f36de82e1278abb02f",
      "versionId": null,
      "s3Throttled": false
    },
    "scanResultDetails": {
      "scanResultStatus": "THREATS_FOUND",
      "threats": [
        {
          "name": "EICAR-Test-File (not a virus)",
          "source": "BITDEFENDER",
          "itemDetails": [{ "hash": "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f", "itemPath": null }]
        }
      ],
      "statusReasons": null
    }
  }
}
```

A clean object has the same shape with `"scanResultStatus": "NO_THREATS_FOUND"`, `"threats": null` and `"statusReasons": null`. `scanStatus` was `COMPLETED` in every event seen; the documentation also lists `SKIPPED` and `FAILED`, which were not observed (see V-002b). `versionId` is null because the test bucket was not versioned; the documents bucket is versioned, so expect a value there.

### IAM role that worked for the protection plan

Terraform will need this. Trust: service principal `malware-protection-plan.guardduty.amazonaws.com`. Permissions, all scoped to the one bucket and to the managed rule `DO-NOT-DELETE-AmazonGuardDutyMalwareProtectionS3*`:

- `events:PutRule`, `DeleteRule`, `PutTargets`, `RemoveTargets` on the managed rule, with the condition `events:ManagedBy = malware-protection-plan.guardduty.amazonaws.com`; and `events:DescribeRule`, `ListTargetsByRule` on it.
- `s3:GetObject`, `GetObjectVersion` on `bucket/*`.
- `s3:PutObjectTagging`, `GetObjectTagging`, `PutObjectVersionTagging`, `GetObjectVersionTagging` on `bucket/*` (tagging action enabled on the plan).
- `s3:PutBucketNotification`, `GetBucketNotification` and `s3:ListBucket` on the bucket.
- `s3:PutObject` on `bucket/malware-protection-resource-validation-object`.
- If the bucket uses SSE-KMS, the role also needs KMS decrypt on the key (not tested here).

An EventBridge rule on the pattern above delivered the events to an SQS queue whose policy allowed `events.amazonaws.com` to send from that rule. The GuardDuty detector did not need to be enabled.

### V-004 test details

Run on 2026-12-16 with a local Python script (boto3 1.45.1, signature v4, virtual-hosted URLs on the regional endpoint `<bucket>.s3.ap-south-1.amazonaws.com`) against two throwaway buckets tagged `project=docvault`, `environment=spike`. Both were deleted and the account was checked afterwards (no buckets, tagged resources, GuardDuty plans, EventBridge rules, queues or roles left). Browser checks used headless Microsoft Edge (Chromium) on a page served from a local origin. Test sizes were tiny (1000 bytes); the 100 MB value is only a number in the policy.

**Presigned PUT** (`put_object` with `ContentType=application/pdf`, `ContentLength=1000`). The URL signs the headers `content-length;content-type;host`; boto3 added no checksum parameters, with the default configuration or with `request_checksum_calculation=when_required`.

| Case | Result |
| --- | --- |
| 1000 bytes, `application/pdf` | 200 |
| 2000 bytes, 999 bytes, or 0 bytes against the signed 1000 | 403 `SignatureDoesNotMatch` |
| `Content-Type: text/plain`, or no `Content-Type` | 403 `SignatureDoesNotMatch` |
| Same URL used a second time within its expiry | 200 (the object is overwritten) |
| Signed size 0 with an empty body | 200 (so the API must reject `size_bytes` below 1) |
| Signed with `IfNoneMatch="*"`: first upload, then replay | 200, then 412 `PreconditionFailed` |

**Presigned POST** (`content-length-range` 1 to 1000 and a `Content-Type` equality condition; the policy also pins `key` and `bucket`).

| Case | Result |
| --- | --- |
| 500 bytes and exactly 1000 bytes, `application/pdf` | 204 |
| 0 bytes | 400 `EntityTooSmall` |
| 1001 bytes | 400 `EntityTooLarge` |
| `Content-Type` field `text/plain`, or the field missing | 403 `AccessDenied` (policy condition failed) |
| `key` changed | 403 `AccessDenied` (policy condition failed) |
| Policy edited to raise the limit | 403 `SignatureDoesNotMatch` |
| Same policy used a second time within its expiry | 204 (the object is overwritten) |

**Browser (Edge, `fetch`).** The S3 bucket needs a CORS rule for the web origin in every case; without one the request fails in the browser.

| Bucket CORS | PUT with `Content-Type` | POST with `FormData` |
| --- | --- | --- |
| None | Preflight fails, nothing stored | `Failed to fetch`, but the valid upload **is stored** (the browser cannot read the response) |
| `PUT` allowed, `AllowedHeaders: content-type` | Valid: 200. Wrong size: 403 readable by the page | Same as no CORS |
| `POST` allowed, no headers | Preflight fails, nothing stored | `fetch` with `FormData` works: valid 204; oversized 400 `EntityTooLarge` readable |

A PUT that also sends `If-None-Match: *` needs `if-none-match` in `AllowedHeaders` as well: without it the preflight fails and nothing is stored; with it the first PUT returned 200 and the replay 412, both readable by the page. The upload does not need `ExposeHeaders` (the ETag is not used; finalization is driven by the scan event, ADR-0005).

**Not tested:** a real 100 MB object, Firefox and Safari, `If-None-Match` on a POST, `If-None-Match` on a versioned bucket, and whether LocalStack enforces signed size and type (it may not, so the worker's re-check matters locally).

### V-004 decision

Use a **presigned PUT** that signs `Content-Length`, `Content-Type` and `If-None-Match: *` (recorded as R-030).

- The API already knows the size and type before signing, so exact enforcement is stricter than a range: S3 stores only an object of exactly the declared size and type.
- No contract change: the browser sends one `fetch` PUT with the headers the API returns. POST would add a `fields` object, `FormData` with the file part last, and range-only enforcement.
- A presigned URL can be replayed until it expires and overwrites the object. `If-None-Match: *` makes the replay fail with 412 (tested for PUT; not for POST). Keep the expiry short.
- Cost of this choice: a PUT rejection is a generic `SignatureDoesNotMatch` instead of POST's readable errors, and the browser sends a CORS preflight. The API validates size and type before signing, so S3 only rejects tampering or client bugs, and the preflight is cached by `MaxAgeSeconds`.
- The API must reject `size_bytes` below 1 and above 104857600, and types outside the allow-list, before signing. S3 enforces only the declared `Content-Type` header, not the bytes, so the worker still sniffs the content and re-checks size and SHA-256.
- The documents bucket (and the local development origin) needs a CORS rule allowing `PUT` with headers `content-type` and `if-none-match`.

### V-005 estimate details

**Source.** The public AWS price-list files for `ap-south-1` (and the global files for CloudFront, Route 53 and Secrets Manager), downloaded on 2026-12-17; the files were published between 2026-11-04 and 2026-12-16. The AWS Pricing Calculator was not used, because the price lists are the same data and can be read without signing in. Prices are in USD, on-demand, and **exclude tax**. No free tier is relied on, except that Cognito's 10,000 free monthly users is permanent and not a 12-month offer. 730 hours a month.

**Unit prices used (Mumbai).**

| Item | Price |
| --- | --- |
| ALB | $0.0239 per hour plus $0.008 per LCU-hour (1 LCU assumed all month) |
| Fargate (x86) | $0.04256 per vCPU-hour, $0.004655 per GB-hour; ARM $0.02383 and $0.00261 |
| RDS PostgreSQL | `db.t4g.micro` $0.021 per hour, `db.t4g.small` $0.042 per hour; gp3 storage $0.131 per GB-month; backups above the free allocation $0.095 per GB-month |
| Public IPv4 | $0.005 per address-hour ($3.65 a month) |
| S3 Standard | $0.025 per GB-month; $0.005 per 1,000 PUT; $0.004 per 10,000 GET |
| GuardDuty Malware Protection for S3 | $0.1125 per GB scanned (first 1 GB free); $0.000271 per request (first 1,000 free) |
| Textract Detect Document Text (async and sync) | $1.50 per 1,000 pages |
| CloudWatch | $0.67 per GB of logs ingested, $0.03 per GB-month stored, $0.10 per alarm |
| KMS | $1 per key-month, $0.03 per 10,000 requests (20,000 a month free) |
| Other | Route 53 $0.50 per zone; Secrets Manager $0.40 per secret; ECR $0.10 per GB-month; SES $0.00016 per email; data transfer out $0.1093 per GB beyond 100 GB a month free |

**Usage assumptions (mine, not measured).** API task 0.5 vCPU and 1 GB, always on, x86. Worker 0.5 vCPU and 1 GB for 40 hours a month, priced at the on-demand rate. RDS `db.t4g.micro`, 20 GB. 100 GB of documents, 5,000 PUT and 50,000 GET requests a month on S3. 10 GB and 3,000 uploads scanned a month. 2,000 OCR pages. Public IPv4: 2 for the ALB, 1 for the API task, the worker's for 40 hours. 2 GB of logs and 10 alarms. 2 KMS keys. 400 emails. 30 GB a month of downloads and responses. Staging up for 24 hours a month.

**Where the $91.70 goes.** ALB 23.29, Fargate API 18.93, RDS 17.95 and public IPv4 11.15 are about 78 percent of it. Everything else is under $4 a line.

**Ways the number moves** (monthly change to the $91.70):

| Change | Effect |
| --- | --- |
| API task on ARM (Graviton) | -8.33 (needs an arm64 image build in CI) |
| API task at 0.25 vCPU and 0.5 GB | -9.47 on x86; with ARM as well, the API costs 5.30 instead of 18.93 (-13.63) |
| ALB charged for less than 1 LCU | up to -5.84 |
| RDS `db.t4g.small` instead of micro | +15.33 |
| Second API task | +22.58 (task plus its IPv4 address) |
| Multi-AZ RDS | +17.95 |
| GuardDuty scanning 100 GB a month | +10.13 |
| Textract on 20,000 pages a month | +27.00 |
| One CloudWatch dashboard, if not in the free allowance | +3.00 |
| Tax | not included (see OQ-020) |

With the two Graviton and 0.25 vCPU changes together the total is about $78, or $90 with 15 percent headroom.

**Not in the price lists or not counted:**
- Fargate Spot (its price changes and is not in the list; the worker is priced at the on-demand rate, so this is conservative).
- SQS (no regional price file; the first 1 million requests a month are free and this system will use far fewer).
- Domain name registration (a separate Route 53 charge: $16 a year for `.com`, $1.33 a month, or $8 a year for `.in`; V-003 already needs a domain, see OQ-022).
- Terraform state bucket, S3 access logs and CloudTrail log storage (a few cents).
- Cognito SMS-based MFA. TOTP authenticator-app MFA is free; SMS goes through SNS and is billed per message, so choose TOTP (FR-AUTH-003 does not say which).
- RDS `db.t4g.micro` has 1 GB of memory. It is the spike's stated assumption, but check it with a realistic data set before production; the next size up is +15.33 a month.

### V-002b details

Read on 2026-12-17 from the AWS GuardDuty User Guide pages "Quotas in Malware Protection for S3", "Capabilities of Malware Protection for S3", "Monitoring S3 object scans in Malware Protection for S3" and "Supportability of Amazon S3 features", plus the document history. The earlier attempt could not read these pages; they are now fetched as plain HTML. Nothing here was tested with real objects: the biggest objects, archives and password-protected files were not uploaded, so the event JSON for non-clean results below is from the documentation, not from a captured event.

**Quotas** (per Region, none adjustable except the bucket count):

| Quota | Value | Meaning for DocVault |
| --- | --- | --- |
| Maximum S3 object size | 100 GB | A thousand times our 100 MB cap (FR-DOC-006); no effect |
| Extracted files | 100,000 | Applies to compound files; the page names MIME email, installers and OpenDocument files, and OOXML files are ZIP archives too. Normal documents are far below it |
| Maximum nesting depth | 100 levels | Same |
| Protected buckets | 1,000 (adjustable) | We need one. The document history says the limit was 25 before and the 1,000 applies to accounts that start using the feature on or after 2026-12-09 |
| Extracted bytes and compression ratio | limits exist, values not published | A decompression bomb is not scanned and returns `UNSUPPORTED` |

The document history says the extracted-file default was raised from 1,000 to 10,000 in September 2025 and both the file and depth quotas were raised again on 2026-06-11. The values above are the ones the quotas page shows today.

**Result statuses** (`scanResultDetails.scanResultStatus`, also the value of the `GuardDutyMalwareScanStatus` tag, with the matching `scanStatus` of the event):

| `scanResultStatus` | `scanStatus` | Meaning |
| --- | --- | --- |
| `NO_THREATS_FOUND`, `THREATS_FOUND` | `COMPLETED` | Observed in V-002 |
| `UNSUPPORTED` | `SKIPPED` | Scan skipped; `statusReasons` has one of `OBJECT_SIZE_LIMIT_EXCEEDED`, `PASSWORD_PROTECTED`, `EXTRACTED_FILE_LIMIT_EXCEEDED`, `EXTRACTED_LEVEL_LIMIT_EXCEEDED`, `EXTRACTED_BYTE_LIMIT_EXCEEDED`, `EXTRACTION_RATIO_LIMIT_EXCEEDED`, `UNSUPPORTED_STORAGE_CLASS` |
| `ACCESS_DENIED` | `SKIPPED` | `statusReasons`: `UNAUTHORIZED_TO_GET_OBJECT`, `UNAUTHORIZED_TO_ASSUME_ROLE`, `SSE_C_ENCRYPTED_OBJECT`, `BUCKET_NOT_FOUND`, or `OBJECT_E_TAG_CHANGED` (the object was replaced after the scan started; the newer object or version is scanned separately) |
| `FAILED` | `FAILED` | Internal error in GuardDuty; the object can be scanned again on demand |

**Encrypted and password-protected files.** GuardDuty supports all file formats. If it can detect that a file is password-protected, it tries common passwords on the original content; if they fail, the scan is skipped (`UNSUPPORTED`, `PASSWORD_PROTECTED`). For formats where it cannot detect password protection, it scans the encrypted bytes as an ordinary file, so a `NO_THREATS_FOUND` result does not mean the hidden content is clean. Client-side-encrypted objects are treated the same way. Server-side encryption with SSE-S3, SSE-KMS and DSSE-KMS (including customer managed keys) is supported, as long as the plan's IAM role may use the key; SSE-C is not supported.

**Other S3 features that matter for the documents bucket.** Versioning is supported and every version is scanned. Objects in S3 Glacier Flexible Retrieval, Glacier Deep Archive and the Intelligent-Tiering Archive tiers cannot be scanned, so the bucket's lifecycle rules must not move objects there before the scan finishes (it takes about a second). Directory buckets (S3 Express One Zone) and Outposts are not supported. A plan can be limited to up to 5 prefixes.

**Conclusion.** The limits do not constrain the design or the 100 MB cap. The one product effect is that password-protected files come back `UNSUPPORTED`, and under ADR-0005 an unsupported result marks the version `rejected`; that is OQ-021.
