# Quick Start Guide 🚀

Get your video processing Lambda function deployed in minutes!

## Prerequisites

1. **AWS CLI** installed and configured
   ```bash
   aws configure
   ```

2. **Docker** installed and running
   ```bash
   docker --version
   ```

3. **OpenAI API Key** with credits
   - Get one at: https://platform.openai.com/api-keys

## 5-Minute Deployment

### Step 1: Set Your OpenAI API Key (REQUIRED)

```bash
export OPENAI_API_KEY="sk-your-key-here"
```

⚠️ **Important**: This sets the API key in Lambda's environment variables, not just your local shell. The Lambda function reads `OPENAI_API_KEY` from its own environment variables.

### Step 2: Deploy to AWS

```bash
chmod +x deploy.sh
./deploy.sh
```

That's it! The script will:
- ✅ Create ECR repository
- ✅ Build Docker image
- ✅ Push to AWS
- ✅ Create/update Lambda function
- ✅ Set OPENAI_API_KEY in Lambda environment variables

## Verify Environment Variables

```bash
# Check that OPENAI_API_KEY is set in Lambda
aws lambda get-function-configuration \
  --function-name video-processor \
  --query 'Environment.Variables.OPENAI_API_KEY' \
  --output text

# Should output: sk-proj-... (your API key)
```

If it shows `None` or is empty, set it manually:

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key-here}"
```

## Test It

```bash
# Invoke the function
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_event.json \
  response.json

# View the result
cat response.json | jq
```

## Expected Output

```json
{
  "statusCode": 200,
  "body": {
    "title": "Rick Astley - Never Gonna Give You Up",
    "summary": "The iconic 1987 music video featuring Rick Astley performing his hit single. The video shows various scenes of Rick singing and dancing with a distinctive 80s aesthetic...",
    "keyPoints": [
      "Classic 1980s pop music performance",
      "Features Rick Astley's signature baritone voice",
      "Became an internet phenomenon through 'rickrolling'"
    ]
  }
}
```

## Connect to Your App

Update `services/api.ts` in your React Native app:

```typescript
const API_BASE_URL = 'YOUR_LAMBDA_FUNCTION_URL';

static async processVideoLink(link: string): Promise<VideoProcessResponse> {
  const response = await fetch(API_BASE_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ link }),
  });

  const data = await response.json();
  return JSON.parse(data.body);
}
```

## Costs

**Per 5-minute video**: ~$0.08
- Whisper API: $0.006
- GPT-4 Vision: $0.05
- GPT-4 Turbo: $0.02
- Lambda: $0.001

## Troubleshooting

### "Configuration error: OPENAI_API_KEY not set"
This means the Lambda function doesn't have the API key in its environment variables.

**Solution**:
```bash
# Set it in Lambda
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key-here}"

# Verify it's set
aws lambda get-function-configuration \
  --function-name video-processor \
  --query 'Environment.Variables'
```

### "Not authorized to perform: sts:GetCallerIdentity"
```bash
aws configure
# Enter your AWS credentials
```

### "OPENAI_API_KEY environment variable not set" (during deployment)
```bash
export OPENAI_API_KEY="sk-your-key-here"
./deploy.sh
```

### "Docker is not running"
```bash
# Start Docker Desktop
open -a Docker  # macOS
# Or start Docker service on Linux
```

## Next Steps

1. ✅ Deploy Lambda (you just did this!)
2. 🔗 Set up API Gateway for HTTP endpoint
3. 📱 Update your frontend app
4. 🎉 Start processing videos!

## Advanced Configuration

Edit `env.example` and deploy again:

```bash
# Longer videos
MAX_VIDEO_DURATION=1200  # 20 minutes

# More frames for detailed analysis
MAX_FRAMES_TO_ANALYZE=20

# Different frame interval
FRAME_EXTRACT_INTERVAL=15  # Every 15 seconds

# Redeploy
./deploy.sh
```

## Support

- Check `README.md` for detailed documentation
- View logs: `aws logs tail /aws/lambda/video-processor --follow`
- Monitor costs: AWS CloudWatch Dashboard

Happy video processing! 🎥✨

