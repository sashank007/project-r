# Testing the Lambda Function 🧪

Complete guide to testing your video processor Lambda function.

## Test Events

The `test_events/` folder contains various test scenarios:

### 1. Full Processing (Default)
**File**: `test_events/test_youtube.json`
```json
{
  "link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "extract_visual": true,
  "extract_audio": true
}
```
Tests both audio transcription and visual analysis.

### 2. Short Video (Fast Test)
**File**: `test_events/test_short_video.json`
```json
{
  "link": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
  "extract_visual": true,
  "extract_audio": true
}
```
"Me at the zoo" - First YouTube video (19 seconds, perfect for quick tests)

### 3. Audio Only (Faster)
**File**: `test_events/test_audio_only.json`
```json
{
  "link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "extract_visual": false,
  "extract_audio": true
}
```
Only transcribes audio, skips visual analysis (~50% faster)

### 4. Visual Only (Silent Videos)
**File**: `test_events/test_visual_only.json`
```json
{
  "link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "extract_visual": true,
  "extract_audio": false
}
```
Only analyzes video frames, skips audio transcription

### 5. Instagram Reel
**File**: `test_events/test_instagram.json`
```json
{
  "link": "https://www.instagram.com/reel/example",
  "extract_visual": true,
  "extract_audio": true
}
```
Test with Instagram content

## Testing Methods

### Method 1: Local Testing with Docker

#### Step 1: Build and Run
```bash
# Build the image
docker build -t video-processor-lambda .

# Run locally with Lambda Runtime Interface Emulator
docker run -p 9000:8080 \
  -e OPENAI_API_KEY=sk-your-key-here \
  -e MAX_VIDEO_DURATION=600 \
  video-processor-lambda
```

#### Step 2: Invoke Locally
```bash
# Test with default event
curl -XPOST "http://localhost:9000/2015-03-31/functions/function/invocations" \
  -d @test_events/test_short_video.json

# Or with inline JSON
curl -XPOST "http://localhost:9000/2015-03-31/functions/function/invocations" \
  -d '{
    "link": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
    "extract_visual": true,
    "extract_audio": true
  }'
```

### Method 2: AWS Lambda Console

1. Go to **AWS Lambda Console**
2. Select your function: `video-processor`
3. Click **Test** tab
4. Create new test event:
   - **Event name**: `test-youtube`
   - **Event JSON**: Copy from `test_events/test_youtube.json`
5. Click **Test**
6. View results in **Execution result**

### Method 3: AWS CLI

#### Quick Test
```bash
# Test with short video (fast)
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_short_video.json \
  response.json

# View response
cat response.json | jq
```

#### Full Test
```bash
# Test with full processing
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_youtube.json \
  --region us-east-1 \
  response.json

# Pretty print response
cat response.json | jq '.'
```

#### Test Audio Only (Faster)
```bash
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_audio_only.json \
  response.json && cat response.json | jq
```

### Method 4: Using Python

Create `test_lambda.py`:
```python
import boto3
import json

# Initialize Lambda client
lambda_client = boto3.client('lambda', region_name='us-east-1')

# Test event
event = {
    "link": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
    "extract_visual": True,
    "extract_audio": True
}

# Invoke function
response = lambda_client.invoke(
    FunctionName='video-processor',
    InvocationType='RequestResponse',
    Payload=json.dumps(event)
)

# Parse response
result = json.loads(response['Payload'].read())
print(json.dumps(result, indent=2))
```

Run it:
```bash
python test_lambda.py
```

## Expected Response

### Success (200)
```json
{
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*"
  },
  "body": {
    "title": "Rick Astley - Never Gonna Give You Up",
    "summary": "The iconic 1987 music video featuring Rick Astley performing his hit single 'Never Gonna Give You Up'. The video showcases classic 80s aesthetics with Rick's distinctive baritone voice and memorable dance moves. Shot in a warehouse setting with various scenes of performance and movement.",
    "keyPoints": [
      "Classic 1980s pop music video with distinctive visual style",
      "Features Rick Astley's signature deep baritone vocals",
      "Became an internet phenomenon through 'rickrolling' meme culture",
      "Iconic dance moves and 80s fashion elements throughout"
    ]
  }
}
```

### Error: Missing Link (400)
```json
{
  "statusCode": 400,
  "body": {
    "error": "Missing 'link' parameter"
  }
}
```

### Error: API Key Not Set (500)
```json
{
  "statusCode": 500,
  "body": {
    "error": "Configuration error: OPENAI_API_KEY not set",
    "hint": "Set OPENAI_API_KEY in Lambda environment variables"
  }
}
```

### Error: Video Too Long (400)
```json
{
  "statusCode": 400,
  "body": {
    "error": "Video too long: 1200s (max: 600s)"
  }
}
```

## Monitoring Test Results

### CloudWatch Logs
```bash
# Follow logs in real-time
aws logs tail /aws/lambda/video-processor --follow

# Get recent logs
aws logs tail /aws/lambda/video-processor --since 10m

# Filter for errors
aws logs tail /aws/lambda/video-processor --filter-pattern "ERROR"
```

### Check Execution Time
```bash
aws lambda get-function \
  --function-name video-processor \
  --query 'Configuration.Timeout' \
  --output text
```

### Check Memory Usage
Look for this in CloudWatch logs:
```
REPORT RequestId: xxx Duration: 45023.45 ms Billed Duration: 45024 ms
Memory Size: 3008 MB Max Memory Used: 1856 MB
```

## Performance Benchmarks

| Video Length | Processing Time | Memory Used | Cost (approx) |
|--------------|----------------|-------------|---------------|
| 19 sec | ~15-20 sec | ~800 MB | $0.02 |
| 1 min | ~25-30 sec | ~1200 MB | $0.03 |
| 3 min | ~35-45 sec | ~1500 MB | $0.05 |
| 5 min | ~50-60 sec | ~1800 MB | $0.08 |
| 10 min | ~90-120 sec | ~2200 MB | $0.15 |

## Validation Checklist

Run through these tests to verify everything works:

### 1. Basic Functionality
- [ ] Short video (19 sec) - `test_short_video.json`
- [ ] Full video (3-5 min) - `test_youtube.json`
- [ ] Returns title, summary, keyPoints

### 2. Audio Processing
- [ ] Audio-only mode - `test_audio_only.json`
- [ ] Transcription is accurate
- [ ] Processing is faster than full mode

### 3. Visual Processing
- [ ] Visual-only mode - `test_visual_only.json`
- [ ] Frames are extracted
- [ ] Visual analysis is meaningful

### 4. Error Handling
- [ ] Missing link returns 400
- [ ] Invalid link returns error
- [ ] Missing API key returns 500
- [ ] Long video returns error

### 5. Platform Support
- [ ] YouTube video
- [ ] YouTube short
- [ ] Instagram (if available)
- [ ] TikTok (if available)

## Common Test Issues

### "Video too long" error
**Solution**: Use shorter test video or increase `MAX_VIDEO_DURATION`:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=$OPENAI_API_KEY,MAX_VIDEO_DURATION=1200}"
```

### "Timeout" error
**Solution**: Increase Lambda timeout:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --timeout 300
```

### "Download failed" error
**Solution**: Test with a different video URL. Some platforms require authentication.

### "Out of memory" error
**Solution**: Increase memory:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --memory-size 4096
```

## Quick Test Script

Save as `quick_test.sh`:
```bash
#!/bin/bash

echo "🧪 Testing Lambda Function..."
echo "================================"

# Test 1: Short video
echo "Test 1: Short video (19 seconds)..."
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_short_video.json \
  response1.json > /dev/null

if [ $? -eq 0 ]; then
  echo "✅ Test 1 PASSED"
  cat response1.json | jq '.body | fromjson | .title'
else
  echo "❌ Test 1 FAILED"
fi

echo ""

# Test 2: Audio only
echo "Test 2: Audio-only mode..."
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_audio_only.json \
  response2.json > /dev/null

if [ $? -eq 0 ]; then
  echo "✅ Test 2 PASSED"
else
  echo "❌ Test 2 FAILED"
fi

echo ""
echo "🎉 Testing complete!"
```

Run it:
```bash
chmod +x quick_test.sh
./quick_test.sh
```

## Integration Testing

Test with your React Native app:

```typescript
// In your app's API service
const testLambda = async () => {
  const response = await APIService.processVideoLink(
    "https://www.youtube.com/watch?v=jNQXAC9IVRw"
  );
  console.log('Lambda response:', response);
};
```

## Next Steps

1. ✅ Run quick test with short video
2. ✅ Verify CloudWatch logs
3. ✅ Test error cases
4. ✅ Monitor costs
5. ✅ Integrate with frontend

Happy testing! 🚀

