# Fix 403 "Missing Authentication Token" Error

## Problem
Getting `403 - {"message":"Missing Authentication Token"}` when calling `/status` endpoint.

This means API Gateway doesn't recognize the route or method.

## Solution

### Check 1: Verify Route Exists

1. Go to API Gateway Console
2. Select your API (ID: `31awa9l9ba`)
3. Check if `/status` resource exists
4. Check if `GET` method exists under `/status`

### Check 2: Verify Method Configuration

The GET method should have:
- **Integration Type**: Lambda Function
- **Lambda Function**: `video-processor`
- **Integration Request**: AWS_PROXY (Lambda Proxy Integration)

### Check 3: Deploy API

**CRITICAL**: After creating/modifying routes, you MUST deploy:

1. Click "Actions" → "Deploy API"
2. Select stage: `Prod` (or your stage name)
3. Click "Deploy"

### Check 4: Verify URL Format

Make sure you're using the correct URL format:
```
https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status?jobId=xxx
```

NOT:
```
https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status/?jobId=xxx  (extra slash)
```

## Quick Fix Steps

### Option A: Re-create the Route (Recommended)

1. **Delete existing /status if it exists**
   - Select `/status` resource
   - Actions → Delete Resource

2. **Create fresh /status resource**
   - Select root `/` resource
   - Actions → Create Resource
   - Name: `status`
   - Path: `/status`
   - Create Resource

3. **Create GET method**
   - Select `/status` resource
   - Actions → Create Method → `GET`
   - Integration: Lambda Function
   - Lambda Function: `video-processor`
   - Save → OK (grant permission)

4. **Configure Query String**
   - Click on GET method
   - Method Request
   - URL Query String Parameters → Add `jobId` (required: ✓)
   - Save

5. **DEPLOY** (Critical!)
   - Actions → Deploy API
   - Stage: `Prod`
   - Deploy

### Option B: Check API Gateway Settings

If route exists, check:
- Method Request → Authorization: Should be `NONE` (unless you want auth)
- Integration Request → Type: Should be `AWS_PROXY`
- Make sure Lambda function name matches exactly: `video-processor`

## Test After Fix

```bash
# Test with a real jobId from a previous request
curl "https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status?jobId=YOUR_JOB_ID"
```

Should return:
```json
{
  "jobId": "xxx",
  "status": "processing",
  ...
}
```

## Common Mistakes

1. ❌ Forgetting to deploy after creating route
2. ❌ Wrong stage name in URL (`Prod` vs `prod` vs `PROD`)
3. ❌ Extra trailing slash in URL
4. ❌ Wrong Lambda function name
5. ❌ Missing query string parameter configuration

