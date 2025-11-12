# Duplicate Job ID Fix 🔧

## Problem

Duplicate job IDs were being created for the same video because:

1. **Frontend uploads video to S3** → Calls API `/process` endpoint
2. **API Gateway handler** generates `job_id_1` (UUID) and starts processing
3. **S3 trigger fires** when upload completes → Generates `job_id_2` (UUID) for the same video
4. **Result**: Same video gets processed twice with different job IDs

## Solution

### Deterministic Job IDs

Job IDs are now generated deterministically from S3 object keys using SHA-256 hashing:

```python
def generate_job_id_from_s3(bucket: str, key: str) -> str:
    combined = f"{bucket}/{key}"
    hash_obj = hashlib.sha256(combined.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()[:16]
    return f"job-{hash_hex}"
```

**Benefits**:
- Same S3 object → Same job ID
- Prevents duplicate jobs
- Allows job lookup by S3 URL

### Duplicate Detection

Both handlers now check for existing jobs before creating new ones:

#### API Gateway Handler
1. Checks if job exists for S3 URL
2. If exists and status is `queued`, `processing`, or `completed` → Returns existing job
3. If exists and status is `failed` → Allows retry (reuses same job ID)
4. Otherwise → Creates new job with deterministic ID

#### S3 Event Handler
1. Checks if job exists for S3 object
2. If exists and status is `queued`, `processing`, or `completed` → Skips processing
3. If exists and status is `failed` → Allows retry
4. Otherwise → Creates new job with deterministic ID

## Implementation Details

### Job ID Generation Rules

| Video Source | Job ID Type | Example |
|-------------|-------------|---------|
| S3 URL (`s3://bucket/key`) | Deterministic (hash) | `job-a1b2c3d4e5f6g7h8` |
| S3 HTTPS URL | Deterministic (hash) | `job-a1b2c3d4e5f6g7h8` |
| External URL (YouTube, etc.) | UUID | `job-550e8400-e29b-41d4-a716-446655440000` |

### Status Handling

| Existing Status | Action |
|----------------|--------|
| `queued` | Return existing job (skip duplicate) |
| `processing` | Return existing job (skip duplicate) |
| `completed` | Return existing job (skip duplicate) |
| `failed` | Allow retry (reuse job ID) |
| Not found | Create new job |

## Flow Diagram

### Before Fix
```
Frontend Upload → S3
    ↓
API /process → job_id_1 (UUID)
    ↓
S3 Trigger → job_id_2 (UUID) ❌ DUPLICATE
```

### After Fix
```
Frontend Upload → S3
    ↓
API /process → Check existing job
    ↓
    ├─ Found? → Return existing job ✅
    └─ Not found? → Create job_id (deterministic)
    ↓
S3 Trigger → Check existing job
    ↓
    ├─ Found? → Skip (already processing) ✅
    └─ Not found? → Create job_id (deterministic) ✅
```

## Benefits

✅ **No Duplicate Jobs**: Same video always gets same job ID  
✅ **Idempotent**: Multiple requests for same video return same job  
✅ **Efficient**: Skips redundant processing  
✅ **Retry Support**: Failed jobs can be retried with same ID  
✅ **Backward Compatible**: External URLs still use UUIDs  

## Logging

The fix includes comprehensive logging:

```json
{
  "event": "existing_job_found",
  "s3_url": "s3://bucket/key",
  "job_id": "job-a1b2c3d4",
  "status": "processing"
}
```

```json
{
  "event": "s3_event_skipped_duplicate",
  "s3_url": "s3://bucket/key",
  "existing_job_id": "job-a1b2c3d4",
  "existing_status": "queued",
  "reason": "Job already exists for this S3 object"
}
```

## Testing

### Test Case 1: Duplicate Prevention
1. Upload video via API Gateway → Gets `job_id_1`
2. S3 trigger fires → Should return `job_id_1` (not create new job)

### Test Case 2: Retry Failed Job
1. Job fails → Status = `failed`
2. Retry via API Gateway → Should reuse same job ID

### Test Case 3: External URLs
1. Process YouTube URL → Gets UUID job ID
2. Process same URL again → Gets different UUID (expected for external URLs)

## Migration Notes

### Existing Jobs
- Old jobs with UUID IDs remain valid
- New S3 uploads will use deterministic IDs
- No migration needed for existing data

### Frontend Impact
- No changes required
- Frontend receives same response format
- May receive existing job ID if duplicate request

## Monitoring

Watch for these log events:
- `existing_job_found` - Job already exists (expected)
- `s3_event_skipped_duplicate` - S3 trigger skipped duplicate
- `api_gateway_existing_job_found` - API Gateway found existing job
- `deterministic_job_id_failed` - Fallback to UUID (should be rare)

## Summary

✅ **Fixed**: Duplicate job IDs for S3 videos  
✅ **Method**: Deterministic job IDs + duplicate detection  
✅ **Impact**: No duplicate processing, better efficiency  
✅ **Compatibility**: Backward compatible with existing jobs  

