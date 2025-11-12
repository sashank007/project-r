# Async Processing Implementation Summary

## Overview

The video processor has been updated to support **asynchronous processing** to avoid API Gateway timeout issues. Instead of waiting for processing to complete, the API returns immediately with a job ID, and clients can poll a status endpoint to check progress.

## Architecture Changes

### Before (Synchronous)
```
POST /process → Process video → Return result (504 timeout if >29s)
```

### After (Asynchronous)
```
POST /process → Return jobId immediately (202 Accepted)
                ↓
         Lambda processes async
                ↓
         Status saved to DynamoDB
                ↓
GET /status?jobId=xxx → Poll for results
```

## Components

### 1. DynamoDB Table
- **Table Name**: `video-processing-jobs`
- **Primary Key**: `jobId` (String)
- **Attributes**:
  - `status`: queued | processing | completed | failed
  - `createdAt`: ISO timestamp
  - `updatedAt`: ISO timestamp
  - `result`: JSON string (when completed)
  - `error`: String (when failed)

### 2. Lambda Function Updates

#### Main Handler (`lambda_handler`)
- Detects status check requests (`/status` endpoint)
- Detects async process requests (`action: "process"`)
- For new processing requests:
  1. Generates unique `jobId`
  2. Saves initial status as "queued"
  3. Invokes Lambda asynchronously to process
  4. Returns `jobId` immediately (202 Accepted)

#### Process Handler (`process_handler`)
- Handles async processing invocations
- Calls `process_video_async()` to process video
- Updates DynamoDB with status and results

#### Helper Functions
- `save_job_status()`: Save/update job status in DynamoDB
- `get_job_status()`: Retrieve job status from DynamoDB
- `process_video_async()`: Async wrapper for video processing
- `process_video_sync()`: Core processing logic (extracted from original handler)

### 3. API Endpoints

#### POST /process
**Request:**
```json
{
  "link": "s3://bucket/key",
  "extract_visual": true,
  "extract_audio": true
}
```

**Response (202 Accepted):**
```json
{
  "jobId": "uuid",
  "status": "queued",
  "message": "Video processing started. Use /status endpoint to check progress."
}
```

#### GET /status?jobId=xxx
**Response (200 OK):**
```json
{
  "jobId": "uuid",
  "status": "processing",
  "createdAt": "2025-01-12T01:00:00.000Z",
  "updatedAt": "2025-01-12T01:00:05.000Z"
}
```

**When completed:**
```json
{
  "jobId": "uuid",
  "status": "completed",
  "result": {
    "title": "...",
    "summary": "...",
    "keyPoints": [...],
    "orientation": "vertical",
    "isScreenRecording": true
  }
}
```

### 4. Frontend Updates

#### API Service (`services/api.ts`)
- `submitVideoForProcessing()`: Submit video, returns `jobId`
- `getJobStatus()`: Check job status
- `pollJobStatus()`: Poll until completion (with progress callback)
- `processVideoLink()`: High-level function that submits and polls
- `processVideoFile()`: Same as above for file uploads

#### UI Updates (`app/(tabs)/index.tsx`)
- Added `processingStatus` state to show current status
- Updated `processFile()` and `processLink()` to use async API
- Progress callback updates UI with status:
  - "Queued..."
  - "Processing video..."
  - "Completed!"
  - "Failed"

## Setup Required

### 1. Create DynamoDB Table
```bash
aws dynamodb create-table \
  --table-name video-processing-jobs \
  --attribute-definitions AttributeName=jobId,AttributeType=S \
  --key-schema AttributeName=jobId,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1
```

### 2. Update Lambda IAM Role
Add permissions for:
- DynamoDB: `PutItem`, `GetItem`, `UpdateItem`
- Lambda: `InvokeFunction` (for async invocation)

See `ASYNC_SETUP.md` for detailed instructions.

### 3. Update Lambda Environment Variables
```bash
DYNAMODB_TABLE_NAME=video-processing-jobs
```

## Benefits

1. **No Timeout Issues**: API returns immediately, no 504 errors
2. **Better UX**: Frontend can show progress updates
3. **Scalable**: Can handle long-running videos without blocking
4. **Resilient**: Failed jobs are tracked in DynamoDB
5. **Backward Compatible**: Can still support sync processing if needed

## Testing

### Test Async Processing
```bash
# Submit job
curl -X POST https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/process \
  -H "Content-Type: application/json" \
  -d '{"link": "s3://project-r-video-uploads/test.mp4"}'

# Response: {"jobId": "xxx", "status": "queued"}

# Check status
curl "https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status?jobId=xxx"

# Poll until completed
# Status will change: queued → processing → completed
```

## Monitoring

- Check CloudWatch Logs for processing progress
- Monitor DynamoDB table for job statuses
- Watch for failed jobs in DynamoDB (`status: "failed"`)

## Future Enhancements

1. **SQS Integration**: Use SQS for better job queuing
2. **WebSocket Updates**: Real-time status updates via WebSocket
3. **Job Expiration**: Auto-cleanup old completed jobs
4. **Retry Logic**: Automatic retry for failed jobs
5. **Batch Processing**: Process multiple videos in parallel

