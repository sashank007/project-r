# Audio Transcription Services

This Lambda function supports multiple transcription services for audio analysis. You can switch between them using the `TRANSCRIPTION_SERVICE` environment variable.

## Supported Services

### 1. AWS Transcribe (Default) ✅ Recommended

**Why use it:**
- ✅ Already in AWS ecosystem (no additional API keys needed)
- ✅ Uses existing Lambda IAM role permissions
- ✅ Reliable and scalable
- ✅ Supports multiple languages
- ✅ Cost-effective: ~$0.024 per minute

**Setup:**
1. Ensure your Lambda execution role has `transcribe:StartTranscriptionJob` and `transcribe:GetTranscriptionJob` permissions
2. Set environment variable: `TRANSCRIPTION_SERVICE=aws_transcribe` (or leave unset, it's the default)

**Required IAM Permissions:**
```json
{
  "Effect": "Allow",
  "Action": [
    "transcribe:StartTranscriptionJob",
    "transcribe:GetTranscriptionJob",
    "transcribe:DeleteTranscriptionJob"
  ],
  "Resource": "*"
}
```

**Note:** AWS Transcribe requires audio files to be uploaded to S3 temporarily. The function automatically handles this and cleans up afterward.

---

### 2. AssemblyAI

**Why use it:**
- ✅ Simple API
- ✅ Fast transcription
- ✅ Good free tier (5 hours/month)
- ✅ Supports speaker diarization
- ✅ No S3 upload required

**Setup:**
1. Sign up at [AssemblyAI](https://www.assemblyai.com/)
2. Get your API key from the dashboard
3. Set Lambda environment variables:
   - `TRANSCRIPTION_SERVICE=assemblyai`
   - `ASSEMBLYAI_API_KEY=your_api_key_here`

**Pricing:** 
- Free tier: 5 hours/month
- Paid: $0.00025 per second (~$0.015/minute)

---

### 3. OpenAI Whisper (Legacy)

**Why use it:**
- ✅ High accuracy
- ✅ Supports many languages
- ⚠️ Requires OpenAI API access with Whisper enabled

**Setup:**
1. Ensure your OpenAI project has Whisper API access enabled
2. Set environment variable: `TRANSCRIPTION_SERVICE=whisper`
3. Ensure `OPENAI_API_KEY` is set

**Pricing:** ~$0.006 per minute

**Note:** If you're seeing "does not have access to model" errors, your OpenAI project doesn't have Whisper enabled. Use AWS Transcribe or AssemblyAI instead.

---

## Configuration

Set the `TRANSCRIPTION_SERVICE` environment variable in your Lambda function:

```bash
# AWS Transcribe (default)
TRANSCRIPTION_SERVICE=aws_transcribe

# AssemblyAI
TRANSCRIPTION_SERVICE=assemblyai
ASSEMBLYAI_API_KEY=your_key_here

# OpenAI Whisper
TRANSCRIPTION_SERVICE=whisper
```

## Comparison

| Service | Cost/min | Setup Complexity | Best For |
|---------|----------|------------------|----------|
| AWS Transcribe | $0.024 | Low (IAM permissions) | AWS-native projects |
| AssemblyAI | $0.015 | Low (API key) | Fast, simple integration |
| Whisper | $0.006 | Medium (API access) | High accuracy needs |

## Troubleshooting

### AWS Transcribe Issues

**Error: "Access Denied"**
- Check Lambda execution role has Transcribe permissions
- Verify S3 bucket permissions for temporary audio storage

**Error: "Job timeout"**
- Increase Lambda timeout (default: 5 minutes)
- Check audio file size (max 2GB)

### AssemblyAI Issues

**Error: "API key invalid"**
- Verify `ASSEMBLYAI_API_KEY` is set correctly
- Check API key hasn't expired

**Error: "Upload failed"**
- Check audio file format (MP3, WAV, etc.)
- Verify file size (max 2GB)

### General Issues

**No transcription returned:**
- Check CloudWatch logs for specific error messages
- Verify audio file exists and is valid
- Check service-specific error logs

## Fallback Behavior

If transcription fails, the function will:
- Log the error
- Return empty string for transcript
- Continue processing with visual analysis only
- Generate summary based on available data

This ensures video processing continues even if transcription fails.

