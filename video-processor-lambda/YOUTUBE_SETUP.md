# YouTube Setup Guide 🎥

## How the Solution Works

### For YouTube Videos (Avoids Bot Detection!)

```
1. Extract video ID from URL
   ↓
2. Get transcript via API (NO DOWNLOAD, NO BOT CHECK!) ✅
   ↓
3. Get metadata via YouTube Data API (optional)
   ↓
4. Download VIDEO-ONLY stream (lighter, less bot detection)
   ↓
5. Extract frames for visual analysis
   ↓
6. Combine transcript + visual analysis → Summary
```

**Key Benefits:**
- ✅ **No audio download** = No bot detection on audio streams
- ✅ **Transcript API** = Works for 70%+ of YouTube videos
- ✅ **Saves money** = No Whisper API cost (~$0.006 saved per video)
- ✅ **Faster** = No audio transcription needed
- ✅ **More reliable** = API-based, not scraping

### For Other Platforms (Instagram, TikTok, etc.)

```
Normal download → Extract audio → Transcribe with Whisper → Analyze
```

---

## Setup Instructions

### Step 1: Get YouTube API Key (5 minutes, FREE)

1. **Go to Google Cloud Console**
   - Visit: https://console.cloud.google.com

2. **Create a Project**
   - Click "Select a project" → "New Project"
   - Name: `video-processor` (or any name)
   - Click "Create"

3. **Enable YouTube Data API v3**
   - Go to "APIs & Services" → "Library"
   - Search for "YouTube Data API v3"
   - Click on it → Click "Enable"

4. **Create API Credentials**
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "API Key"
   - Copy the API key (starts with `AIza...`)

5. **Restrict the API Key** (Recommended)
   - Click on the API key you just created
   - Under "API restrictions":
     - Select "Restrict key"
     - Check only "YouTube Data API v3"
   - Click "Save"

### Step 2: Add to Lambda Environment Variables

```bash
# Set in your environment (for deployment)
export YOUTUBE_API_KEY="AIzaSyDxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"

# Or add directly to Lambda
aws lambda update-function-configuration \
  --function-name video-processor \
  --environment Variables="{
    OPENAI_API_KEY=$OPENAI_API_KEY,
    YOUTUBE_API_KEY=$YOUTUBE_API_KEY
  }"
```

**Note:** YouTube API is OPTIONAL. If not set:
- ✅ Transcript API still works (no auth needed!)
- ❌ Won't get metadata from YouTube API
- ✅ Will fallback to yt-dlp metadata

---

## What You Get

### With YouTube API Key:
- ✅ Video title, description, duration
- ✅ Channel name
- ✅ Thumbnail URL
- ✅ View count, likes (optional)
- ✅ 10,000 quota units/day = ~100 videos free

### Without YouTube API Key:
- ✅ Transcript still works!
- ✅ Basic metadata from yt-dlp
- ❌ No extended metadata

---

## Cost Analysis

### Before (Old Approach):
| Step | Cost |
|------|------|
| Download full video | Free |
| Whisper transcription (5min) | $0.03 |
| GPT-4 Vision (10 frames) | $0.05 |
| GPT-4 summary | $0.02 |
| **Total** | **$0.10** |

### After (New YouTube Approach):
| Step | Cost |
|------|------|
| Transcript API | Free |
| Download video-only | Free |
| YouTube Data API | Free (quota) |
| GPT-4 Vision (10 frames) | $0.05 |
| GPT-4 summary | $0.02 |
| **Total** | **$0.07** |

**Savings: 30% cheaper!** 💰

---

## Testing

### Test with YouTube Video (Has Captions)

```json
{
  "link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
}
```

**Expected Log Output:**
```
✅ Got YouTube transcript without download!
Transcript retrieved: 2847 characters
```

### Test with YouTube Video (No Captions)

Will fallback to video download and visual-only analysis.

### Test with Non-YouTube

Works as before (normal download + Whisper).

---

## Quota Limits

### YouTube Data API v3

**Free Tier:**
- 10,000 quota units per day
- Each video request = 1-5 units
- ~100-500 videos per day free

**What uses quota:**
- `videos.list`: 1 unit
- `captions.list`: 50 units (not used in this implementation)

**Monitor Usage:**
- Go to Google Cloud Console
- APIs & Services → Dashboard
- View quota usage

**If you exceed quota:**
- Wait until next day (resets at midnight PST)
- Or request quota increase (usually approved)

### YouTube Transcript API

**No quota limits!** ✅
- Free to use
- No authentication required
- Works for any video with captions

---

## Troubleshooting

### "Transcript not available"

**Cause:** Video doesn't have captions/subtitles

**Solution:** Will automatically fallback to video download + Whisper

### "YouTube API error"

**Cause:** Invalid API key or quota exceeded

**Solution:**
- Check API key is correct
- Verify quota in Google Cloud Console
- The function still works without API key (uses fallback)

### Still getting "Sign in to confirm you're not a bot"

**Cause:** Video download is still being blocked

**Solutions:**
1. Make sure transcript exists (most YouTube videos have it)
2. Use different test video
3. Add cookies (see YOUTUBE_ALTERNATIVES.md)

---

## How to Get YouTube Cookies (If Needed)

If video-only download still fails:

### Option 1: Browser Extension

1. Install "Get cookies.txt" extension
2. Go to YouTube.com (logged in)
3. Export cookies
4. Upload to S3 or include in deployment

### Option 2: Manual Export

```python
# In lambda_function.py
ydl_opts = {
    'cookiefile': '/path/to/cookies.txt',
    # ... other options
}
```

---

## Environment Variables Summary

```bash
# Required
OPENAI_API_KEY=sk-proj-xxxxx

# Optional but recommended
YOUTUBE_API_KEY=AIzaSyDxxxxx

# Optional configuration
MAX_VIDEO_DURATION=600
FRAME_EXTRACT_INTERVAL=30
MAX_FRAMES_TO_ANALYZE=10
```

---

## Next Steps

1. ✅ Get YouTube API key (5 minutes)
2. ✅ Add to Lambda environment variables
3. ✅ Redeploy Lambda function
4. ✅ Test with YouTube video
5. ✅ Enjoy 30% cost savings! 💰

---

## Quick Deploy

```bash
# Set both API keys
export OPENAI_API_KEY="sk-proj-xxxxx"
export YOUTUBE_API_KEY="AIzaSyDxxxxx"

# Deploy
./deploy.sh
```

That's it! Your Lambda function now intelligently handles YouTube videos without hitting bot detection! 🎉

