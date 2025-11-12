# API Gateway Timeout Optimization

## Problem

API Gateway REST API has a **maximum timeout of 29 seconds**. When video processing takes longer than this, you get a `504 Gateway Timeout` error even though Lambda completes successfully.

## Solution Implemented: Combined API Calls

For **screen recordings**, we now combine OCR extraction and visual analysis into a **single API call** instead of making two separate calls. This reduces processing time significantly.

### Before (Sequential):
1. Screen recording detection (Vision API) - ~3-5 seconds
2. OCR extraction (Vision API) - ~10-15 seconds  
3. Visual analysis (Vision API) - ~10-15 seconds
4. Summary generation (Chat API) - ~3-5 seconds
**Total: ~26-40 seconds** ❌ (exceeds 29s timeout)

### After (Optimized):
1. Screen recording detection (Vision API) - ~3-5 seconds
2. **Combined OCR + Visual analysis** (Vision API) - ~12-18 seconds
3. Summary generation (Chat API) - ~3-5 seconds
**Total: ~18-28 seconds** ✅ (within timeout)

## Additional Optimizations

### 1. Reduce Frame Sampling
- Screen recordings: Sample ~5 frames instead of all frames
- Non-screen recordings: Sample ~10 frames

### 2. Optimize Token Limits
- Combined call uses `max_completion_tokens=1500` (efficient for both tasks)
- Summary generation uses `max_completion_tokens=800`

## API Gateway Configuration Options

### Option 1: Increase API Gateway Timeout (Recommended)

**For REST API:**
- Maximum timeout: **29 seconds** (hard limit)
- Current Lambda timeout: 300 seconds (5 minutes)

**For HTTP API:**
- Maximum timeout: **30 seconds** (still limited)
- Better performance and lower cost

**To update API Gateway timeout:**
```bash
# For REST API
aws apigateway update-stage \
  --rest-api-id YOUR_API_ID \
  --stage-name prod \
  --patch-ops op=replace,path=/timeoutInMillis,value=29000

# For HTTP API (if using)
aws apigatewayv2 update-stage \
  --api-id YOUR_API_ID \
  --stage-name $default \
  --timeout-in-ms 30000
```

### Option 2: Async Processing Pattern (For Longer Videos)

If videos consistently take >30 seconds, implement async processing:

1. **Immediate Response**: Return job ID immediately
2. **Background Processing**: Process video asynchronously
3. **Status Endpoint**: Poll for completion status
4. **Result Storage**: Store results in DynamoDB or S3

**Implementation Steps:**
1. Create DynamoDB table for job status
2. Modify Lambda to:
   - Return job ID immediately (status: "processing")
   - Process in background
   - Update DynamoDB when complete
3. Create status check endpoint
4. Update frontend to poll for results

### Option 3: Use Step Functions (For Complex Workflows)

For very long videos or complex processing:
- Use AWS Step Functions to orchestrate
- Can handle up to 1 year execution time
- Better error handling and retries

## Monitoring

Check CloudWatch Logs for processing times:
```bash
aws logs filter-log-events \
  --log-group-name /aws/lambda/video-processor \
  --filter-pattern "processing_complete" \
  --start-time $(date -d '1 hour ago' +%s)000
```

Look for logs showing:
- `"event": "processing_complete"`
- Time between `"lambda_invoked"` and `"processing_complete"`

## Expected Performance

After optimization:
- **Short videos (<2 min)**: ~15-20 seconds ✅
- **Medium videos (2-5 min)**: ~20-28 seconds ✅
- **Long videos (>5 min)**: May still timeout - consider async processing

## Testing

Test with a screen recording video:
```bash
curl -X POST https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/process \
  -H "Content-Type: application/json" \
  -d '{
    "link": "s3://project-r-video-uploads/your-video.mp4"
  }'
```

Monitor CloudWatch Logs to verify processing completes within 29 seconds.

