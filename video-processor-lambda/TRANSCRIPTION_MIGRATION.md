# Migration from Whisper to Alternative Transcription Services

## Quick Migration Guide

If Whisper is not working, you can easily switch to AWS Transcribe or AssemblyAI.

### Option 1: AWS Transcribe (Recommended) ✅

**Why switch:**
- No API key needed
- Already in AWS ecosystem
- Reliable and scalable
- Uses existing Lambda IAM role

**Steps:**

1. **Add IAM permissions to Lambda execution role:**

```bash
# Get your Lambda execution role name
aws lambda get-function-configuration \
  --function-name video-processor \
  --query 'Role' \
  --output text

# Add Transcribe permissions (replace ROLE_NAME with actual role)
aws iam attach-role-policy \
  --role-name ROLE_NAME \
  --policy-arn arn:aws:iam::aws:policy/AmazonTranscribeFullAccess
```

Or create a custom policy with minimal permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:GetTranscriptionJob",
        "transcribe:DeleteTranscriptionJob",
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "*"
    }
  ]
}
```

2. **Set environment variable (optional, it's already the default):**

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{TRANSCRIPTION_SERVICE=aws_transcribe}"
```

3. **Done!** No code changes needed. The function will automatically use AWS Transcribe.

---

### Option 2: AssemblyAI

**Why switch:**
- Simple API
- Fast transcription
- Good free tier (5 hours/month)

**Steps:**

1. **Sign up for AssemblyAI:**
   - Go to https://www.assemblyai.com/
   - Create an account
   - Get your API key from the dashboard

2. **Set Lambda environment variables:**

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{
    TRANSCRIPTION_SERVICE=assemblyai,
    ASSEMBLYAI_API_KEY=your_api_key_here
  }"
```

3. **Done!** The function will use AssemblyAI for transcription.

---

## What Changed?

### Before (Whisper only):
```python
# Only Whisper was supported
transcript = transcribe_audio(audio_path)  # Used Whisper
```

### After (Multiple services):
```python
# Now supports multiple services via environment variable
transcript = transcribe_audio(audio_path)  
# Uses AWS Transcribe (default), AssemblyAI, or Whisper
# Based on TRANSCRIPTION_SERVICE environment variable
```

### Code Structure:
- `transcribe_audio()` - Main function (routes to correct service)
- `transcribe_audio_aws()` - AWS Transcribe implementation
- `transcribe_audio_assemblyai()` - AssemblyAI implementation  
- `transcribe_audio_whisper()` - Whisper implementation (legacy)

---

## Testing

After switching services, test with a short video:

```bash
# Test with AWS Transcribe (default)
aws lambda invoke \
  --function-name video-processor \
  --payload '{"link":"https://youtube.com/watch?v=SHORT_VIDEO"}' \
  response.json

# Check CloudWatch logs for transcription service used
aws logs tail /aws/lambda/video-processor --follow
```

Look for:
- ✅ `"Transcribing audio with AWS Transcribe..."` (AWS Transcribe)
- ✅ `"Transcribing audio with AssemblyAI..."` (AssemblyAI)
- ✅ `"Transcribing audio with OpenAI Whisper..."` (Whisper)

---

## Troubleshooting

### AWS Transcribe Issues

**Error: "Access Denied"**
```bash
# Check Lambda role has Transcribe permissions
aws iam list-attached-role-policies --role-name YOUR_ROLE_NAME

# If missing, add permissions (see Option 1 above)
```

**Error: "Job timeout"**
- Increase Lambda timeout (default: 5 minutes)
- Check audio file size (max 2GB for Transcribe)

### AssemblyAI Issues

**Error: "API key invalid"**
- Verify `ASSEMBLYAI_API_KEY` is set correctly
- Check API key hasn't expired
- Ensure `TRANSCRIPTION_SERVICE=assemblyai` is set

### Fallback Behavior

If transcription fails with any service:
- ✅ Function continues processing
- ✅ Visual analysis still works
- ✅ Summary generated from visual content only
- ⚠️ Transcript will be empty string

---

## Cost Comparison

| Service | Cost per minute | Free Tier |
|---------|----------------|-----------|
| AWS Transcribe | $0.024 | None |
| AssemblyAI | $0.015 | 5 hours/month |
| Whisper | $0.006 | None |

**Recommendation:** Use AWS Transcribe if you're already on AWS, or AssemblyAI if you want a free tier.

---

## Rollback

To go back to Whisper:

```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{TRANSCRIPTION_SERVICE=whisper}"
```

**Note:** Ensure your OpenAI project has Whisper access enabled, otherwise you'll get the same error.

---

## Need Help?

- See [TRANSCRIPTION_SERVICES.md](TRANSCRIPTION_SERVICES.md) for detailed service documentation
- See [ENVIRONMENT_VARIABLES.md](ENVIRONMENT_VARIABLES.md) for environment variable setup
- Check CloudWatch logs for specific error messages

