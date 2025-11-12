# S3 Event Trigger Setup 🎬

Automatically process videos when they're uploaded to S3! This eliminates race conditions and manual API calls.

## How It Works

```
User uploads video → S3 → Lambda triggered automatically → Video processed
```

**Benefits:**
- ✅ **No race conditions** - S3 only triggers after upload completes
- ✅ **Automatic processing** - No need to call API after upload
- ✅ **Reliable** - S3 guarantees delivery of events
- ✅ **Scalable** - Handles multiple concurrent uploads

## Architecture

```
┌─────────────┐
│   Client    │ Uploads video.mp4
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  S3 Bucket   │ s3://bucket/uploads/video.mp4
└──────┬──────┘
       │
       │ S3 Event Notification
       ▼
┌─────────────┐
│   Lambda     │ Processes video automatically
└─────────────┘
```

## Setup Instructions

### Step 1: Add S3 Invoke Permission to Lambda

S3 needs permission to invoke your Lambda function:

```bash
aws lambda add-permission \
  --function-name video-processor \
  --statement-id s3-trigger-permission \
  --action lambda:InvokeFunction \
  --principal s3.amazonaws.com \
  --source-arn arn:aws:s3:::project-r-video-uploads \
  --region us-east-1
```

**Windows:**
```cmd
aws lambda add-permission ^
  --function-name video-processor ^
  --statement-id s3-trigger-permission ^
  --action lambda:InvokeFunction ^
  --principal s3.amazonaws.com ^
  --source-arn arn:aws:s3:::project-r-video-uploads ^
  --region us-east-1
```

### Step 2: Configure S3 Event Notification

#### Option A: Using Script (Recommended)

**Linux/Mac:**
```bash
chmod +x setup-s3-trigger.sh
./setup-s3-trigger.sh
```

**Windows:**
```cmd
setup-s3-trigger.bat
```

#### Option B: Manual Setup via AWS Console

1. Go to **S3 Console** → Select your bucket (`project-r-video-uploads`)
2. Go to **Properties** tab → Scroll to **Event notifications**
3. Click **Create event notification**
4. Configure:
   - **Event name**: `video-processor-trigger`
   - **Prefix**: `uploads/`
   - **Suffix**: `.mp4`
   - **Event types**: Select `All object create events`
   - **Destination**: Select `Lambda function`
   - **Lambda function**: Select `video-processor`
5. Click **Save changes**

#### Option C: Using AWS CLI

```bash
# Get Lambda function ARN
FUNCTION_ARN=$(aws lambda get-function \
  --function-name video-processor \
  --query 'Configuration.FunctionArn' \
  --output text)

# Create notification configuration
cat > notification-config.json <<EOF
{
  "LambdaFunctionConfigurations": [
    {
      "Id": "video-processor-trigger",
      "LambdaFunctionArn": "$FUNCTION_ARN",
      "Events": ["s3:ObjectCreated:*"],
      "Filter": {
        "Key": {
          "FilterRules": [
            {"Name": "prefix", "Value": "uploads/"},
            {"Name": "suffix", "Value": ".mp4"}
          ]
        }
      }
    }
  ]
}
EOF

# Apply configuration
aws s3api put-bucket-notification-configuration \
  --bucket project-r-video-uploads \
  --notification-configuration file://notification-config.json
```

## Configuration Options

### File Filters

The default configuration processes:
- **Prefix**: `uploads/` - Only files in uploads folder
- **Suffix**: `.mp4` - Only MP4 files

To process all video files in any folder:

```json
{
  "FilterRules": [
    {"Name": "suffix", "Value": ".mp4"}
  ]
}
```

To process multiple formats:

```json
{
  "FilterRules": [
    {"Name": "prefix", "Value": "uploads/"}
  ]
}
```

Then update Lambda code to accept all video extensions (already done).

### Event Types

- `s3:ObjectCreated:*` - All create events (PUT, POST, COPY, etc.)
- `s3:ObjectCreated:Put` - Only PUT requests
- `s3:ObjectCreated:Post` - Only POST requests

## Testing

### 1. Upload a Test Video

```bash
# Upload a test video
aws s3 cp test-video.mp4 s3://project-r-video-uploads/uploads/test.mp4
```

### 2. Check CloudWatch Logs

```bash
# Watch Lambda logs
aws logs tail /aws/lambda/video-processor --follow
```

Look for:
- ✅ `"event": "s3_event_detected"` - S3 event received
- ✅ `"event": "s3_event_processing"` - Processing started
- ✅ `"event": "async_processing_start"` - Video processing begins

### 3. Check Job Status

```bash
# Get all jobs
curl https://your-api-gateway-url/status
```

## Event Flow

1. **User uploads video** to `s3://bucket/uploads/video.mp4`
2. **S3 triggers Lambda** with event notification
3. **Lambda receives S3 event**:
   ```json
   {
     "Records": [{
       "eventSource": "aws:s3",
       "s3": {
         "bucket": {"name": "project-r-video-uploads"},
         "object": {"key": "uploads/video.mp4"}
       }
     }]
   }
   ```
4. **Lambda extracts S3 URL**: `s3://bucket/uploads/video.mp4`
5. **Lambda processes video** automatically (same as API call)
6. **Result saved to DynamoDB** with job status

## Troubleshooting

### Lambda Not Being Triggered

**Check S3 notification configuration:**
```bash
aws s3api get-bucket-notification-configuration \
  --bucket project-r-video-uploads
```

**Check Lambda permissions:**
```bash
aws lambda get-policy \
  --function-name video-processor
```

Should include:
```json
{
  "Statement": [{
    "Principal": {"Service": "s3.amazonaws.com"},
    "Action": "lambda:InvokeFunction"
  }]
}
```

### Wrong Files Being Processed

**Check filter rules:**
- Prefix should match your upload folder
- Suffix should match file extensions you want

**Update Lambda code** to filter by extension (already implemented).

### Processing Fails

**Check CloudWatch logs** for specific errors:
- S3 access permissions
- Video format issues
- Processing timeouts

## Multiple Buckets

To process videos from multiple buckets:

1. Add notification to each bucket
2. Add Lambda permission for each bucket:
   ```bash
   aws lambda add-permission \
     --function-name video-processor \
     --statement-id s3-trigger-bucket2 \
     --action lambda:InvokeFunction \
     --principal s3.amazonaws.com \
     --source-arn arn:aws:s3:::bucket2-name
   ```

## Disabling Auto-Processing

To disable automatic processing:

```bash
# Remove notification configuration
aws s3api put-bucket-notification-configuration \
  --bucket project-r-video-uploads \
  --notification-configuration '{}'
```

Or remove via AWS Console:
1. S3 → Bucket → Properties → Event notifications
2. Delete the notification

## Cost Considerations

- **S3 Event Notifications**: Free
- **Lambda Invocations**: Pay per invocation (same as API calls)
- **Processing**: Same cost as manual API calls

No additional cost for using S3 triggers!

## Related Files

- `lambda_function.py` - S3 event handler (`handle_s3_event()`)
- `setup-s3-trigger.sh` - Setup script (Linux/Mac)
- `setup-s3-trigger.bat` - Setup script (Windows)

## Next Steps

After setup:
1. ✅ Upload a test video to S3
2. ✅ Check CloudWatch logs
3. ✅ Verify job appears in `/status` endpoint
4. ✅ Test with your frontend upload flow

Your videos will now process automatically! 🎉

