# Lambda Environment Variables Configuration 🔐

This document explains how environment variables work in AWS Lambda for the video processor function.

## How Lambda Environment Variables Work

AWS Lambda functions have their **own environment variables** that are separate from your local shell. When you set an environment variable in Lambda, it's stored in AWS and injected into the function's runtime environment.

## Required Environment Variable

### OPENAI_API_KEY (Required)

**Purpose**: Authenticates API calls to OpenAI services (Whisper, GPT-4 Vision, GPT-4 Turbo)

**How to Set**:

#### During Deployment (Automatic)

The `deploy.sh` script automatically sets this from your local environment:

```bash
# 1. Set in your local shell
export OPENAI_API_KEY="sk-proj-your-key-here"

# 2. Run deployment (it will copy the key to Lambda)
./deploy.sh
```

The script includes this command:
```bash
--environment Variables="{OPENAI_API_KEY=$OPENAI_API_KEY}"
```

#### Manually via AWS CLI

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key-here}" \
  --region us-east-1
```

#### Via AWS Console

1. Go to **AWS Lambda Console**
2. Select your function (`video-processor`)
3. Go to **Configuration** → **Environment variables**
4. Click **Edit**
5. Add:
   - **Key**: `OPENAI_API_KEY`
   - **Value**: `sk-proj-your-key-here`
6. Click **Save**

## Optional Environment Variables

### TRANSCRIPTION_SERVICE (Optional)
- **Default**: `aws_transcribe`
- **Purpose**: Choose audio transcription service
- **Options**: 
  - `aws_transcribe` - AWS Transcribe (recommended, no API key needed)
  - `assemblyai` - AssemblyAI (requires ASSEMBLYAI_API_KEY)
  - `whisper` - OpenAI Whisper (requires OpenAI API with Whisper access)
- **Example**: `TRANSCRIPTION_SERVICE=assemblyai`

### ASSEMBLYAI_API_KEY (Optional)
- **Required if**: `TRANSCRIPTION_SERVICE=assemblyai`
- **Purpose**: API key for AssemblyAI transcription service
- **How to get**: Sign up at https://www.assemblyai.com/
- **Example**: `ASSEMBLYAI_API_KEY=your_api_key_here`

### MAX_VIDEO_DURATION (Optional)
- **Default**: `600` (10 minutes)
- **Purpose**: Maximum video length in seconds
- **Example**: `1200` for 20-minute videos

### FRAME_EXTRACT_INTERVAL (Optional)
- **Default**: `5` (5 seconds)
- **Purpose**: Extract 1 frame every N seconds from the video
- **Note**: Lower values extract more frames for comprehensive analysis
- **Example**: `3` for very detailed analysis, `10` for faster processing

### MAX_FRAMES_TO_ANALYZE (Optional)
- **Default**: `100`
- **Purpose**: Maximum number of frames to extract and analyze
- **Note**: All extracted frames are processed in batches for comprehensive video understanding
- **Example**: `50` for shorter videos, `200` for very long videos

### FRAMES_PER_BATCH (Optional)
- **Default**: `15`
- **Purpose**: Number of frames to process per GPT-4 Vision API call
- **Note**: Frames are processed in batches and results are accumulated for comprehensive analysis
- **Example**: `10` for more detailed per-batch analysis, `20` for faster processing

## Setting Multiple Variables

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{
    OPENAI_API_KEY=sk-your-key,
    TRANSCRIPTION_SERVICE=aws_transcribe,
    MAX_VIDEO_DURATION=1200,
    FRAME_EXTRACT_INTERVAL=5,
    MAX_FRAMES_TO_ANALYZE=100,
    FRAMES_PER_BATCH=15
  }"
```

**Example with AssemblyAI:**
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{
    OPENAI_API_KEY=sk-your-key,
    TRANSCRIPTION_SERVICE=assemblyai,
    ASSEMBLYAI_API_KEY=your-assemblyai-key
  }"
```

**Note**: The entire `Variables` object replaces all existing variables, so include all of them when updating.

## Verifying Environment Variables

### Check All Variables

```bash
aws lambda get-function-configuration \
  --function-name video-processor \
  --query 'Environment.Variables' \
  --output json
```

**Example output**:
```json
{
  "OPENAI_API_KEY": "sk-proj-...",
  "MAX_VIDEO_DURATION": "600",
  "FRAME_EXTRACT_INTERVAL": "5",
  "MAX_FRAMES_TO_ANALYZE": "100",
  "FRAMES_PER_BATCH": "15"
}
```

### Check Specific Variable

```bash
aws lambda get-function-configuration \
  --function-name video-processor \
  --query 'Environment.Variables.OPENAI_API_KEY' \
  --output text
```

## How the Lambda Function Uses It

In `lambda_function.py`:

```python
import os

# Get from Lambda environment variables (NOT your local shell)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# Validate at startup
if not OPENAI_API_KEY:
    logger.error("OPENAI_API_KEY environment variable is not set!")

# Validate in handler
def lambda_handler(event, context):
    if not OPENAI_API_KEY:
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": "Configuration error: OPENAI_API_KEY not set",
                "hint": "Set OPENAI_API_KEY in Lambda environment variables"
            })
        }
```

## Security Best Practices

### ✅ DO

1. **Use AWS Secrets Manager** for production:
   ```python
   import boto3
   
   def get_secret():
       client = boto3.client('secretsmanager')
       response = client.get_secret_value(SecretId='openai-api-key')
       return json.loads(response['SecretString'])['OPENAI_API_KEY']
   ```

2. **Rotate keys regularly**: Update in Lambda when you rotate

3. **Use IAM policies**: Restrict who can view/edit Lambda environment variables

4. **Monitor usage**: Set up CloudWatch alarms for unusual API usage

### ❌ DON'T

1. **Don't hardcode keys** in `lambda_function.py`
2. **Don't commit keys** to version control
3. **Don't share keys** in documentation or screenshots
4. **Don't use test keys** in production

## Common Errors

### Error: "Configuration error: OPENAI_API_KEY not set"

**Cause**: Lambda doesn't have the API key in its environment variables

**Solution**:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key-here}"
```

### Error: "Invalid API key"

**Cause**: The key is set but is incorrect or expired

**Solutions**:
1. Get a new key from https://platform.openai.com/api-keys
2. Update Lambda:
   ```bash
   aws lambda update-function-configuration \
     --function-name video-processor \
     --environment Variables="{OPENAI_API_KEY=sk-new-key-here}"
   ```

### Variables showing as `None`

**Cause**: Variables weren't set during deployment

**Solution**: Set them manually (see above)

## Updating After Deployment

If you need to change the API key after deployment:

```bash
# Option 1: AWS CLI
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-new-key-here}"

# Option 2: Re-run deployment script
export OPENAI_API_KEY="sk-new-key-here"
./deploy.sh
```

## Environment Variables in Different Environments

### Local Testing

```bash
export OPENAI_API_KEY="sk-test-key"
python -c "from lambda_function import lambda_handler; ..."
```

### Lambda (Development)

```bash
aws lambda update-function-configuration \
  --function-name video-processor-dev \
  --environment Variables="{OPENAI_API_KEY=sk-dev-key}"
```

### Lambda (Production)

```bash
aws lambda update-function-configuration \
  --function-name video-processor-prod \
  --environment Variables="{OPENAI_API_KEY=sk-prod-key}"
```

## Monitoring

### CloudWatch Logs

Check if the function is reading the variable correctly:

```bash
aws logs tail /aws/lambda/video-processor --follow
```

Look for:
- ✅ `"event": "lambda_start"` - Function started
- ❌ `"OPENAI_API_KEY not found"` - Key missing

### Test After Setting

```bash
# Set the variable
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key}"

# Wait a moment for update
sleep 5

# Test it
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_event.json \
  response.json

# Check result
cat response.json
```

## Summary

✅ Lambda environment variables are **separate** from your local shell  
✅ Set via AWS CLI, Console, or deployment script  
✅ Function validates `OPENAI_API_KEY` on every invocation  
✅ Returns clear error if missing  
✅ Easy to verify and update  

Need help? Check the [QUICKSTART.md](QUICKSTART.md) or [README.md](README.md) for more details!

