# Async Processing Fix

## Problem

Jobs were being queued but not processing. The Lambda function was returning immediately but the async invocation wasn't happening.

## Root Cause

Lambda functions terminate when the handler returns. Background threads started with `threading.Thread()` may not complete before Lambda freezes/terminates the execution environment, causing the async Lambda invocation to never happen.

## Solution

Changed from background thread to synchronous invocation (before returning):

**Before (Broken):**
```python
# Background thread - might not complete before Lambda terminates
bg_thread = threading.Thread(target=background_setup, daemon=True)
bg_thread.start()
return response  # Lambda might terminate before thread completes
```

**After (Fixed):**
```python
# Invoke synchronously before returning
# InvocationType='Event' still returns immediately after queuing
lambda_client.invoke(
    FunctionName=function_name,
    InvocationType='Event',  # Async invocation
    Payload=json.dumps({...})
)
return response  # Invocation already queued
```

## What Changed

1. **Removed background thread** - No longer using `threading.Thread()`
2. **Synchronous invocation** - Lambda invoke happens before returning
3. **Better error handling** - Errors are logged and job status is updated
4. **Better logging** - More detailed logs to track async invocation

## Verification

After deploying, check CloudWatch logs for:

### Successful Flow:
1. `"event": "job_queued"` - Job created
2. `"event": "invoking_async_processing"` - Starting async invocation
3. `"event": "async_invocation_triggered"` - Invocation queued successfully
4. `"event": "async_process_request_detected"` - Async handler received request
5. `"event": "process_handler_start"` - Processing started
6. `"event": "async_processing_start"` - Video processing begins

### If Still Not Working

Check for these errors:

#### 1. Permission Error
```
"error": "AccessDeniedException" or "is not authorized to perform: lambda:InvokeFunction"
```
**Fix:** Add Lambda invoke permission to execution role:
```json
{
  "Effect": "Allow",
  "Action": "lambda:InvokeFunction",
  "Resource": "arn:aws:lambda:*:*:function:video-processor"
}
```

#### 2. Function Name Error
```
"error": "Function not found" or "ResourceNotFoundException"
```
**Fix:** Check `AWS_LAMBDA_FUNCTION_NAME` environment variable matches actual function name.

#### 3. Event Structure Error
```
"event": "invalid_process_request"
```
**Fix:** Check that async invocation payload includes `action`, `jobId`, and `link` fields.

## Testing

1. **Deploy the fix:**
```bash
./deploy.sh
```

2. **Test with a video:**
```bash
curl -X POST https://your-api-gateway-url/process \
  -H "Content-Type: application/json" \
  -d '{"link": "s3://bucket/video.mp4"}'
```

3. **Check CloudWatch logs:**
```bash
aws logs tail /aws/lambda/video-processor --follow
```

4. **Verify processing started:**
Look for `"event": "process_handler_start"` in logs within a few seconds.

5. **Check job status:**
```bash
curl https://your-api-gateway-url/status?jobId=YOUR_JOB_ID
```

## Expected Behavior

1. **Immediate response (202 Accepted)** with `jobId`
2. **Within 1-2 seconds:** Async invocation queued
3. **Within 5 seconds:** Processing starts (logs show `process_handler_start`)
4. **Processing time:** Depends on video length (typically 30-60 seconds for 5-min video)
5. **Status updates:** Job status changes from `queued` → `processing` → `completed`

## Troubleshooting Checklist

- [ ] Lambda execution role has `lambda:InvokeFunction` permission
- [ ] `AWS_LAMBDA_FUNCTION_NAME` environment variable is set correctly
- [ ] Function name matches actual Lambda function name
- [ ] CloudWatch logs show `async_invocation_triggered` event
- [ ] CloudWatch logs show `async_process_request_detected` event
- [ ] No errors in CloudWatch logs related to invocation

## Related Files

- `lambda_function.py` - Main handler and async processing logic
- `ASYNC_IMPLEMENTATION.md` - Overall async architecture
- `ASYNC_SETUP.md` - Setup instructions

