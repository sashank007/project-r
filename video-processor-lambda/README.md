# Video Processor Lambda Function 🎥

aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 590183960846.dkr.ecr.us-east-1.amazonaws.com


docker build -t project-r .
docker tag project-r:latest 590183960846.dkr.ecr.us-east-1.amazonaws.com/project-r:latest

AWS Lambda function that processes video links and generates comprehensive AI-powered summaries combining both audio transcription and visual analysis.

## Features

- 📥 **Download videos** from multiple platforms (YouTube, Instagram, TikTok, Twitter, etc.)
- 🎤 **Audio transcription** using AWS Transcribe, AssemblyAI, or OpenAI Whisper (configurable)
- 👁️ **Visual analysis** using GPT-4 Vision (analyzes video frames)
- 🤖 **AI summarization** combining audio and visual content
- 🎯 **Key points extraction** (3-5 main takeaways)
- ⚡ **Serverless deployment** on AWS Lambda

## Architecture

```
Video Link → Download → Extract Audio & Frames → Transcribe + Analyze → GPT-4 Summary → Results
```

**Based on OpenAI Cookbook**: This implementation follows the approach described in the [OpenAI Cookbook for Video Understanding](https://cookbook.openai.com/examples/gpt_with_vision_for_video_understanding), which demonstrates how to process videos by:
1. Extracting frames from video using OpenCV
2. Encoding frames as base64
3. Sending multiple frames to GPT-4 Vision in a single request
4. Combining visual analysis with audio transcription for comprehensive summaries

## Supported Platforms

- YouTube (youtube.com, youtu.be)
- Instagram Reels (instagram.com)
- TikTok (tiktok.com)
- Twitter/X (twitter.com, x.com)
- Vimeo (vimeo.com)
- And many more supported by yt-dlp

## Prerequisites

1. **AWS Account** with permissions to create Lambda functions
2. **OpenAI API Key** with access to:
   - GPT-4 Vision (image analysis)
   - GPT-4 Turbo (text summarization)
   - (Optional) Whisper API for audio transcription, or use AWS Transcribe/AssemblyAI instead
3. **Docker** installed locally for building the Lambda image

**Note**: For audio transcription, you can use:
- **AWS Transcribe** (default, no API key needed, uses Lambda IAM role)
- **AssemblyAI** (requires API key, see [TRANSCRIPTION_SERVICES.md](TRANSCRIPTION_SERVICES.md))
- **OpenAI Whisper** (requires OpenAI API with Whisper access enabled)

## Setup Instructions

### 1. Configure Environment Variables

Copy `.env.example` to `.env` and add your OpenAI API key:

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 2. Build Docker Image

```bash
# Build the Lambda container image
docker build -t video-processor-lambda .
```

### 3. Test Locally (Optional)

```bash
# Run locally using AWS Lambda Runtime Interface Emulator
docker run -p 9000:8080 \
  -e OPENAI_API_KEY=your_key_here \
  video-processor-lambda

# Test with curl
curl -XPOST "http://localhost:9000/2015-03-31/functions/function/invocations" \
  -d '{
    "link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
  }'
```

### 4. Deploy to AWS Lambda

#### Option A: Using AWS ECR (Recommended)

```bash
# Set your OpenAI API key (REQUIRED)
export OPENAI_API_KEY="sk-your-openai-api-key-here"

# 1. Create ECR repository
aws ecr create-repository --repository-name video-processor-lambda

# 2. Login to ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com

# 3. Tag image
docker tag video-processor-lambda:latest \
  YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/video-processor-lambda:latest

# 4. Push to ECR
docker push YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/video-processor-lambda:latest

# 5. Create Lambda function with OPENAI_API_KEY from environment variable
aws lambda create-function \
  --function-name video-processor \
  --package-type Image \
  --code ImageUri=YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/video-processor-lambda:latest \
  --role arn:aws:iam::YOUR_ACCOUNT_ID:role/lambda-execution-role \
  --timeout 300 \
  --memory-size 3008 \
  --environment Variables="{OPENAI_API_KEY=$OPENAI_API_KEY}"
```

**Note**: The Lambda function reads `OPENAI_API_KEY` from Lambda environment variables, not from your local environment.

#### Option B: Using AWS Console

1. Go to AWS Lambda Console
2. Create Function → Container Image
3. Provide container image URI from ECR
4. Configure:
   - **Memory**: 3008 MB (recommended)
   - **Timeout**: 300 seconds (5 minutes)
   - **Environment Variables**: 
     - Key: `OPENAI_API_KEY`
     - Value: `sk-your-openai-api-key-here`

**Important**: The function will fail with a configuration error if `OPENAI_API_KEY` is not set in Lambda environment variables.

### 5. Set up API Gateway (Optional)

To expose as HTTP endpoint:

```bash
# Create REST API
aws apigateway create-rest-api --name video-processor-api

# Create resource and method
# Link to Lambda function
# Deploy to stage

# Your endpoint will be:
# https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod/process
```

## API Reference

### Request Format

```json
{
  "link": "https://youtube.com/watch?v=example",
  "extract_visual": true,    // optional, default: true
  "extract_audio": true      // optional, default: true
}
```

### Response Format (Success)

```json
{
  "statusCode": 200,
  "body": {
    "title": "How to Build Better Habits",
    "summary": "A comprehensive guide on building sustainable habits through small, incremental changes and maintaining consistency over time. The video demonstrates practical techniques using visual examples and real-world scenarios.",
    "keyPoints": [
      "Start with tiny habits that take less than 2 minutes",
      "Stack new habits onto existing ones for better retention",
      "Track your progress daily to maintain motivation",
      "Focus on identity-based habits rather than outcome-based goals"
    ]
  }
}
```

### Error Response

```json
{
  "statusCode": 400,
  "body": {
    "error": "Missing 'link' parameter"
  }
}
```

## Configuration

Environment variables you can customize:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | Required. Your OpenAI API key |
| `MAX_VIDEO_DURATION` | 600 | Maximum video length in seconds |
| `FRAME_EXTRACT_INTERVAL` | 30 | Extract 1 frame every N seconds |
| `MAX_FRAMES_TO_ANALYZE` | 10 | Max frames to send to GPT-4 Vision |

## Cost Estimates

**Per video (5-minute duration):**

- **Whisper API**: ~$0.006 (5 min × $0.006/min)
- **GPT-4 Vision**: ~$0.05 (5 frames × ~$0.01/frame)
- **GPT-4 Turbo**: ~$0.02 (for summarization)
- **Lambda**: ~$0.001 (300s × 3GB memory)
- **Total**: ~$0.08 per video

Bulk processing (100 videos/day) ≈ $8/day

## Limitations

1. **Video Duration**: Default max 10 minutes (configurable)
2. **Lambda Timeout**: Maximum 15 minutes (AWS limit)
3. **Memory**: Requires at least 2GB, recommended 3GB
4. **Concurrent Executions**: May need to request limit increase for high volume

## Troubleshooting

### "Configuration error: OPENAI_API_KEY not set"
- **Cause**: Lambda environment variable `OPENAI_API_KEY` is missing
- **Solution**: Set it in Lambda Configuration → Environment Variables
  ```bash
  aws lambda update-function-configuration \
    --function-name video-processor \
    --environment Variables="{OPENAI_API_KEY=sk-your-key-here}"
  ```

### "Video too long" error
- Increase `MAX_VIDEO_DURATION` environment variable
- Or filter long videos in your frontend

### "Timeout" error
- Increase Lambda timeout (max 15 minutes)
- Reduce `MAX_FRAMES_TO_ANALYZE`
- Disable visual analysis for faster processing

### "Out of memory" error
- Increase Lambda memory allocation
- Reduce frame extraction interval

### "Download failed" error
- Check if platform is supported by yt-dlp
- Some platforms may require authentication
- Update yt-dlp version in requirements.txt

### "OpenAI API error"
- Check your API key is valid
- Ensure you have credits in your OpenAI account
- Verify API key has access to Whisper and GPT-4 Vision

## Performance Optimization

1. **Disable visual analysis** for faster processing:
   ```json
   {"link": "...", "extract_visual": false}
   ```

2. **Process shorter videos** for better costs

3. **Adjust frame interval** based on video type:
   - Talking head videos: 60s interval
   - Educational content: 30s interval
   - Fast-paced content: 15s interval

## Development

### Local Testing

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY=your_key

# Test the function
python -c "
import json
from lambda_function import lambda_handler

class Context:
    aws_request_id = 'test-123'

event = {'link': 'https://youtube.com/watch?v=test'}
result = lambda_handler(event, Context())
print(json.dumps(result, indent=2))
"
```

### Updating the Function

```bash
# Rebuild image
docker build -t video-processor-lambda .

# Push to ECR
docker push YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/video-processor-lambda:latest

# Update Lambda
aws lambda update-function-code \
  --function-name video-processor \
  --image-uri YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/video-processor-lambda:latest
```

## Frontend Integration

Update your React Native app's API service (`services/api.ts`):

```typescript
const API_BASE_URL = 'https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod';

static async processVideoLink(link: string): Promise<VideoProcessResponse> {
  const response = await fetch(`${API_BASE_URL}/process`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ link }),
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  const data = await response.json();
  return data;
}
```

## Security Best Practices

1. ✅ Store OpenAI API key in AWS Secrets Manager
2. ✅ Use IAM roles with least privilege
3. ✅ Enable AWS WAF on API Gateway
4. ✅ Implement rate limiting
5. ✅ Add authentication to API Gateway
6. ✅ Monitor costs with CloudWatch alarms

## Monitoring

CloudWatch metrics to monitor:

- `Duration`: Processing time per video
- `Errors`: Failed processing attempts
- `Throttles`: Rate limiting issues
- `ConcurrentExecutions`: Parallel processing load

## License

Part of the Video Memory App project.

## Support

For issues or questions, refer to the main project documentation.

