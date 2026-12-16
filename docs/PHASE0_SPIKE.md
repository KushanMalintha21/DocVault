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
| ALB | 1 load balancer, low traffic | |
| Fargate API | 1 task, smallest practical size, always on | |
| Fargate Spot worker | Mostly idle, a few hours a month | |
| RDS PostgreSQL 16 | Smallest burstable instance, single-AZ, 20 GB storage, 7-day backups | |
| Public IPv4 addresses | ALB subnets plus task addresses, count them | |
| S3 documents | Estimate GB (for example 100 GB), requests low | |
| S3 web bucket and CloudFront | Small SPA, low traffic | |
| GuardDuty Malware Protection | GB scanned per month | |
| Textract | Pages per month needing OCR (for example 2,000) | |
| Cognito | Under 100 users | |
| Route 53 and ACM | One hosted zone | |
| KMS, SSM, ECR | A few keys, standard parameters, small images | |
| CloudWatch Logs and alarms | 14-day retention, a handful of alarms | |
| CloudTrail | One management-events trail | |
| SES | A few hundred emails | |
| **Total** | | |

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
| V-001 Textract | 2026-12-17 | Pass | Async job on a 1-page PDF in `ap-south-1` succeeded with 99.7 to 100% confidence. Limits from the AWS docs: PDF and TIFF 500 MB and 3,000 pages (async); JPEG and PNG 10 MB; sync is 1 page and 10 MB. GIF is not supported. Price found: $1.50 per 1,000 pages for Detect Document Text (US West (Oregon); the Mumbai price was not shown on the pricing page, so confirm it in the Pricing Calculator); free tier for new accounts is 1,000 pages a month for 3 months |
| V-002 GuardDuty Malware Protection | 2026-12-17 | Pass (limits still to confirm, see V-002b) | A plan on a test bucket in `ap-south-1` went ACTIVE. Clean file: `NO_THREATS_FOUND`; EICAR: `THREATS_FOUND` (engine BITDEFENDER). Both events arrived about 1 second after upload and the objects were tagged `GuardDutyMalwareScanStatus`. Price from the pricing page: US East (N. Virginia) $0.09 per GB scanned and about $0.215 per 1,000 objects; free tier 1,000 requests and 1 GB a month; the Mumbai price was not shown, so confirm it in the Pricing Calculator. Not tested: unsupported, failed or oversized objects |
| V-003 SES production access | | | |
| V-004 Presigned PUT versus POST | | | |
| V-005 Cost estimate | | | |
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

A clean object has the same shape with `"scanResultStatus": "NO_THREATS_FOUND"`, `"threats": null` and `"statusReasons": null`. `scanStatus` was `COMPLETED` in every event seen; other values were not observed. `versionId` is null because the test bucket was not versioned; the documents bucket is versioned, so expect a value there.

### IAM role that worked for the protection plan

Terraform will need this. Trust: service principal `malware-protection-plan.guardduty.amazonaws.com`. Permissions, all scoped to the one bucket and to the managed rule `DO-NOT-DELETE-AmazonGuardDutyMalwareProtectionS3*`:

- `events:PutRule`, `DeleteRule`, `PutTargets`, `RemoveTargets` on the managed rule, with the condition `events:ManagedBy = malware-protection-plan.guardduty.amazonaws.com`; and `events:DescribeRule`, `ListTargetsByRule` on it.
- `s3:GetObject`, `GetObjectVersion` on `bucket/*`.
- `s3:PutObjectTagging`, `GetObjectTagging`, `PutObjectVersionTagging`, `GetObjectVersionTagging` on `bucket/*` (tagging action enabled on the plan).
- `s3:PutBucketNotification`, `GetBucketNotification` and `s3:ListBucket` on the bucket.
- `s3:PutObject` on `bucket/malware-protection-resource-validation-object`.
- If the bucket uses SSE-KMS, the role also needs KMS decrypt on the key (not tested here).

An EventBridge rule on the pattern above delivered the events to an SQS queue whose policy allowed `events.amazonaws.com` to send from that rule. The GuardDuty detector did not need to be enabled.
