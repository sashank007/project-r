# Async Processing Setup Guide

## Overview

The video processor now supports **async processing** to avoid API Gateway timeouts. Instead of waiting for processing to complete, the API returns immediately with a job ID, and you can poll a status endpoint to check progress.

## Architecture

```
1. POST /process → Returns jobId immediately (202 Accepted)
   ↓
2. Lambda processes video asynchronously
   ↓
3. Status saved to DynamoDB
   ↓
4. GET /status?jobId=xxx → Poll for results
```

## Setup Steps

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

Add DynamoDB permissions to your Lambda execution role:

```bash
# Get your role name
ROLE_NAME="video-processor-role"

# Create policy document
cat > dynamodb-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:UpdateItem"
      ],
      "Resource": "arn:aws:dynamodb:us-east-1:YOUR_ACCOUNT_ID:table/video-processing-jobs"
    }
  ]
}
EOF

# Attach policy
aws iam put-role-policy \
  --role-name $ROLE_NAME \
  --policy-name DynamoDBVideoJobsPolicy \
  --policy-document file://dynamodb-policy.json
```

Also ensure Lambda can invoke itself (for async processing):

```bash
aws iam attach-role-policy \
  --role-name $ROLE_NAME \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

# Add Lambda invoke permission
cat > lambda-invoke-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "lambda:InvokeFunction"
      ],
      "Resource": "arn:aws:lambda:us-east-1:YOUR_ACCOUNT_ID:function:video-processor"
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name $ROLE_NAME \
  --policy-name LambdaInvokeSelfPolicy \
  --policy-document file://lambda-invoke-policy.json
```

### 3. Update Lambda Environment Variables

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{
    OPENAI_API_KEY=your_key,
    S3_BUCKET_NAME=project-r-video-uploads,
    S3_REGION=us-east-1,
    DYNAMODB_TABLE_NAME=video-processing-jobs
  }" \
  --region us-east-1
```

### 4. Set Up API Gateway Routes

Ensure your API Gateway has two routes:

1. **POST /process** - Submit video for processing
2. **GET /status** - Check job status

Both routes should point to the same Lambda function.

## API Usage

### Submit Video for Processing

```bash
curl -X POST https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/process \
  -H "Content-Type: application/json" \
  -d '{
    "link": "s3://project-r-video-uploads/video.mp4"
  }'
```

**Response (202 Accepted):**
```json
{
  "jobId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "message": "Video processing started. Use /status endpoint to check progress."
}
```

### Check Job Status

```bash
curl "https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status?jobId=550e8400-e29b-41d4-a716-446655440000"
```

**Response (200 OK):**

**While processing:**
```json
{
  "jobId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "createdAt": "2025-01-12T01:00:00.000Z",
  "updatedAt": "2025-01-12T01:00:05.000Z"
}
```

**When complete:**
```json
{
  "jobId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "createdAt": "2025-01-12T01:00:00.000Z",
  "updatedAt": "2025-01-12T01:02:30.000Z",
  "result": {
    "title": "Video Title",
    "summary": "Video summary...",
    "keyPoints": ["Point 1", "Point 2"],
    "orientation": "vertical",
    "isScreenRecording": true
  }
}
```

**If failed:**
```json
{
  "jobId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "failed",
  "createdAt": "2025-01-12T01:00:00.000Z",
  "updatedAt": "2025-01-12T01:01:00.000Z",
  "error": "Error message here"
}
```

## Job Status Values

- `queued` - Job created, waiting to start
- `processing` - Video is being processed
- `completed` - Processing finished successfully
- `failed` - Processing failed (check `error` field)

## Frontend Integration

See `ASYNC_FRONTEND.md` for React Native frontend integration examples.

## Troubleshooting

### "Job not found" error
- Check DynamoDB table exists
- Verify table name matches `DYNAMODB_TABLE_NAME` env var
- Check IAM permissions for DynamoDB access

### "Lambda invocation failed"
- Verify Lambda execution role has `lambda:InvokeFunction` permission
- Check function name matches `AWS_LAMBDA_FUNCTION_NAME` env var

### Jobs stuck in "processing"
- Check CloudWatch Logs for errors
- Verify Lambda timeout is sufficient (300 seconds recommended)
- Check DynamoDB write permissions

