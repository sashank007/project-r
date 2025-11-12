# Test Events 🧪

Pre-configured test events for the video processor Lambda function.

## Quick Start

### Local Testing
```bash
cd ..
chmod +x test_local.sh
export OPENAI_API_KEY="sk-your-key-here"
./test_local.sh
```

### AWS Testing
```bash
cd ..
chmod +x test_aws.sh
./test_aws.sh
```

### Manual Testing
```bash
# Using AWS CLI
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_short_video.json \
  response.json

cat response.json | jq
```

## Available Test Events

### 1. `test_short_video.json` ⚡ (RECOMMENDED FOR QUICK TESTS)
**Video**: "Me at the zoo" - First YouTube video (19 seconds)
**URL**: https://www.youtube.com/watch?v=jNQXAC9IVRw
**Processing Time**: ~15-20 seconds
**Cost**: ~$0.02

Perfect for:
- ✅ Quick verification
- ✅ CI/CD pipeline tests
- ✅ Development testing

### 2. `test_youtube.json` 🎵
**Video**: Rick Astley - Never Gonna Give You Up (3:33)
**URL**: https://www.youtube.com/watch?v=dQw4w9WgXcQ
**Processing Time**: ~40-50 seconds
**Cost**: ~$0.06

Perfect for:
- ✅ Full feature testing
- ✅ Audio + visual analysis
- ✅ Production-like testing

### 3. `test_audio_only.json` 🎤
Same video, but **skips visual analysis** (faster)
**Processing Time**: ~25-30 seconds
**Cost**: ~$0.03

Perfect for:
- ✅ Podcast/interview content
- ✅ Cost optimization
- ✅ Faster processing

### 4. `test_visual_only.json` 👁️
Same video, but **skips audio transcription**
**Processing Time**: ~20-25 seconds
**Cost**: ~$0.04

Perfect for:
- ✅ Silent videos
- ✅ Visual tutorials
- ✅ Animation content

### 5. `test_instagram.json` 📸
Instagram Reel example (you'll need a real Instagram URL)
**Note**: Replace with actual Instagram reel URL

## Test Workflow

```mermaid
graph LR
    A[Choose Test Event] --> B{Where?}
    B -->|Local| C[./test_local.sh]
    B -->|AWS| D[./test_aws.sh]
    C --> E[View Results]
    D --> E
    E --> F{Success?}
    F -->|Yes| G[✅ Deploy]
    F -->|No| H[🔍 Debug]
```

## Expected Results

All tests should return:
```json
{
  "statusCode": 200,
  "body": {
    "title": "Video Title Here",
    "summary": "Comprehensive summary...",
    "keyPoints": [
      "Point 1",
      "Point 2",
      "Point 3"
    ]
  }
}
```

## Customizing Tests

Create your own test event:

```json
{
  "link": "YOUR_VIDEO_URL_HERE",
  "extract_visual": true,
  "extract_audio": true
}
```

Save as `test_events/test_custom.json` and run:
```bash
aws lambda invoke \
  --function-name video-processor \
  --payload file://test_events/test_custom.json \
  response.json
```

## Troubleshooting

### Test fails with "Configuration error"
**Solution**: Set OPENAI_API_KEY in Lambda:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{OPENAI_API_KEY=sk-your-key}"
```

### Test times out
**Solution**: Use shorter video or increase timeout:
```bash
aws lambda update-function-configuration \
  --function-name video-processor \
  --timeout 300
```

### Video download fails
**Solution**: Try a different video URL. Some platforms require authentication.

## Performance Comparison

| Test Event | Video Length | Processing Time | Cost | Best For |
|------------|--------------|----------------|------|----------|
| test_short_video | 19s | ~15-20s | $0.02 | Quick tests |
| test_youtube | 3m 33s | ~40-50s | $0.06 | Full testing |
| test_audio_only | 3m 33s | ~25-30s | $0.03 | Audio content |
| test_visual_only | 3m 33s | ~20-25s | $0.04 | Silent videos |

## Next Steps

1. ✅ Run `test_short_video.json` first
2. ✅ Verify results look good
3. ✅ Try `test_youtube.json` for full test
4. ✅ Test error cases
5. ✅ Integrate with your app

Happy testing! 🚀

