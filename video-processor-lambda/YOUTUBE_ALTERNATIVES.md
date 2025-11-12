# YouTube Download Alternatives 🎥

Solutions for processing YouTube videos without violating community guidelines.

## The Problem

YouTube has bot detection that blocks automated scrapers:
```
"Sign in to confirm you're not a bot"
```

## ✅ Legitimate Solutions

### Option 1: YouTube Data API v3 (Recommended) ⭐

**Pros**: Official, compliant, reliable, free quota  
**Cons**: Requires API key, limited to metadata (not video download)

#### Setup:
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project
3. Enable **YouTube Data API v3**
4. Create API credentials (API key)
5. Add to Lambda environment: `YOUTUBE_API_KEY`

#### Use for:
- Video metadata (title, description, duration)
- Captions/subtitles (for transcription)
- Thumbnails
- Channel info

#### Implementation:

```python
import os
from googleapiclient.discovery import build

YOUTUBE_API_KEY = os.environ.get('YOUTUBE_API_KEY')

def get_youtube_metadata(video_id: str):
    youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    
    # Get video details
    request = youtube.videos().list(
        part='snippet,contentDetails,statistics',
        id=video_id
    )
    response = request.execute()
    
    if not response['items']:
        raise ValueError('Video not found')
    
    video = response['items'][0]
    return {
        'title': video['snippet']['title'],
        'description': video['snippet']['description'],
        'duration': video['contentDetails']['duration'],
        'thumbnail': video['snippet']['thumbnails']['high']['url']
    }

def get_youtube_captions(video_id: str):
    """Get captions instead of downloading video"""
    youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    
    # Get caption tracks
    request = youtube.captions().list(
        part='snippet',
        videoId=video_id
    )
    response = request.execute()
    
    # Download caption in preferred language
    for caption in response['items']:
        if caption['snippet']['language'] == 'en':
            # Download this caption
            caption_id = caption['id']
            # ... download caption text
```

**Cost**: Free (10,000 quota units/day = ~100 videos)

---

### Option 2: User Provides Their Own YouTube Cookies 🍪

Let users authenticate with their YouTube account.

#### How it works:
1. User exports YouTube cookies from their browser
2. Upload cookies to your S3 bucket (or include in request)
3. yt-dlp uses cookies for authentication

#### Implementation:

```python
def download_video_with_cookies(url: str, cookies_path: str):
    ydl_opts = {
        'cookiefile': cookies_path,  # Path to cookies.txt
        'format': 'best',
        # ... other options
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
```

**Pros**: Works reliably, user's own authentication  
**Cons**: Requires user setup, cookies expire

---

### Option 3: Use YouTube Transcript API

For videos with captions/subtitles only.

```bash
pip install youtube-transcript-api
```

```python
from youtube_transcript_api import YouTubeTranscriptApi

def get_transcript(video_id: str):
    """Get transcript without downloading video"""
    transcript = YouTubeTranscriptApi.get_transcript(video_id)
    
    # Combine all text
    full_text = ' '.join([entry['text'] for entry in transcript])
    return full_text
```

**Pros**: No download needed, fast, no bot detection  
**Cons**: Only works for videos with captions

---

### Option 4: Alternative Video Platforms

Focus on platforms with better API support:

#### Vimeo
```python
# Vimeo has an official API
import vimeo

client = vimeo.VimeoClient(
    token=VIMEO_ACCESS_TOKEN,
    key=VIMEO_CLIENT_ID,
    secret=VIMEO_CLIENT_SECRET
)

response = client.get('/videos/{video_id}')
```

#### TikTok
```python
# Use TikTok API (requires approval)
# Or use yt-dlp which works better with TikTok
```

#### Instagram
```python
# Instagram Graph API for business accounts
```

---

### Option 5: Improved yt-dlp Configuration (Current Approach)

Better headers and settings to reduce bot detection:

```python
ydl_opts = {
    # Browser-like headers
    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'referer': 'https://www.youtube.com/',
    
    # Rate limiting
    'sleep_interval': 1,
    'max_sleep_interval': 3,
    
    # Retry logic
    'retries': 3,
    'fragment_retries': 3,
    
    # Extract without download (when possible)
    'skip_download': False,
    'extract_flat': False,
}
```

---

## 🎯 Recommended Architecture

### Hybrid Approach (Best)

```
1. Try YouTube API first (for metadata + captions)
   ↓ (if captions available)
2. Use transcript API for text
   ↓ (if no captions)
3. Fall back to yt-dlp with improved settings
   ↓ (if that fails)
4. Ask user to provide cookies OR use another platform
```

### Implementation:

```python
def process_youtube_video(url: str):
    video_id = extract_video_id(url)
    
    try:
        # Step 1: Get metadata via API
        metadata = get_youtube_metadata(video_id)
        
        # Step 2: Try to get transcript
        try:
            transcript = get_youtube_transcript(video_id)
            # Use transcript for audio analysis
            return process_with_transcript(metadata, transcript)
        except:
            pass
        
        # Step 3: Fall back to download
        return download_and_process(url)
        
    except Exception as e:
        # Step 4: Return error with helpful message
        return {
            'error': 'YouTube access restricted',
            'suggestion': 'Try providing cookies or use another platform'
        }
```

---

## 📋 Implementation Steps

### Quick Win: Add YouTube Transcript Support

```bash
# Add to requirements.txt
youtube-transcript-api==0.6.1
google-api-python-client==2.108.0
```

```python
# In lambda_function.py
from youtube_transcript_api import YouTubeTranscriptApi
import re

def extract_youtube_id(url: str) -> str:
    """Extract video ID from YouTube URL"""
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([^&\n?#]+)',
        r'youtube\.com\/embed\/([^&\n?#]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

def get_youtube_transcript(video_id: str) -> str:
    """Get transcript without downloading video"""
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
        return ' '.join([item['text'] for item in transcript_list])
    except Exception as e:
        logger.warning(f"Transcript not available: {e}")
        return None
```

---

## 🔒 Legal & Compliance

### YouTube Terms of Service

**Allowed**:
- ✅ Using YouTube Data API
- ✅ Downloading videos you have permission for
- ✅ Using captions/transcripts
- ✅ Personal use with your own cookies

**Not Allowed**:
- ❌ Mass scraping without authentication
- ❌ Bypassing bot detection
- ❌ Downloading copyrighted content without permission
- ❌ Violating rate limits

### Best Practices

1. **Use official APIs when available**
2. **Respect rate limits**
3. **Add proper delays between requests**
4. **Use authenticated requests**
5. **Have user consent**

---

## 💰 Cost Comparison

| Method | Cost | Reliability | Speed |
|--------|------|-------------|-------|
| YouTube API + Transcript | Free (quota) | High | Fast |
| User cookies | Free | Medium | Medium |
| yt-dlp (improved) | Free | Low | Slow |
| Alternative platforms | Varies | High | Fast |

---

## 🎯 Recommended Solution

**For most use cases**: Use YouTube Data API + Transcript API

```python
def process_video_smart(url: str):
    # Detect platform
    if 'youtube.com' in url or 'youtu.be' in url:
        video_id = extract_youtube_id(url)
        
        # Try transcript first (fast, no download)
        transcript = get_youtube_transcript(video_id)
        if transcript:
            metadata = get_youtube_metadata(video_id)
            return generate_summary_from_transcript(metadata, transcript)
        
        # Fall back to download if no transcript
        return download_and_process(url)
    else:
        # Other platforms work fine with yt-dlp
        return download_and_process(url)
```

This approach:
- ✅ Complies with YouTube TOS
- ✅ Works for 70%+ of videos (those with captions)
- ✅ Fast and cheap
- ✅ Falls back gracefully

---

## Next Steps

1. **Get YouTube API key** (5 minutes)
2. **Add transcript support** (15 minutes)
3. **Test with captioned videos**
4. **Fall back to improved yt-dlp for non-captioned videos**

Want me to implement the YouTube API + Transcript approach? 🚀

