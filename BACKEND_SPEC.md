# Backend API Specification

This document outlines the required backend API for the Video Memory App.

## Overview

The backend should accept video URLs and return AI-generated summaries, titles, and key points.

## API Endpoint

### Process Video Link

**Endpoint**: `/api/process`  
**Method**: `POST`  
**Content-Type**: `application/json`

#### Request Body

```json
{
  "link": "https://youtube.com/watch?v=example"
}
```

#### Response (Success - 200 OK)

```json
{
  "title": "How to Build Better Habits",
  "summary": "A comprehensive guide on building sustainable habits through small, incremental changes and maintaining consistency over time.",
  "keyPoints": [
    "Start with tiny habits that take less than 2 minutes",
    "Stack new habits onto existing ones",
    "Track your progress daily for motivation",
    "Focus on identity-based habits rather than outcome-based"
  ]
}
```

#### Response Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | string | Yes | The title of the video |
| `summary` | string | Yes | A comprehensive summary (recommended 100-300 words) |
| `keyPoints` | array of strings | Yes | 3-5 main takeaways from the video |

#### Error Responses

**Invalid Link (400 Bad Request)**
```json
{
  "error": "Invalid video URL",
  "message": "The provided URL is not a valid video link"
}
```

**Processing Failed (500 Internal Server Error)**
```json
{
  "error": "Processing failed",
  "message": "Unable to extract content from video"
}
```

**Rate Limit Exceeded (429 Too Many Requests)**
```json
{
  "error": "Rate limit exceeded",
  "message": "Please try again in a few minutes"
}
```

## Supported Platforms

The backend should support processing videos from:
- YouTube (youtube.com, youtu.be)
- Instagram Reels (instagram.com/reel/)
- TikTok (tiktok.com)
- Twitter/X (twitter.com, x.com)
- Other video platforms as needed

## Processing Requirements

### 1. Video Extraction
- Extract video content from the provided URL
- Handle different URL formats for each platform
- Support both short-form and long-form content

### 2. Content Analysis
- Generate accurate titles if not available
- Create concise yet comprehensive summaries
- Extract 3-5 most important key points
- Ensure content is relevant and actionable

### 3. Quality Guidelines
- **Title**: 50-100 characters, descriptive
- **Summary**: 100-300 words, capture main themes
- **Key Points**: 3-5 bullet points, 10-30 words each
- All text should be clear, concise, and grammatically correct

## Optional Enhancements

### Authentication (Future)
If you plan to add user authentication:

**Request Headers**:
```
Authorization: Bearer <token>
```

### Extended Response (Future)
Additional fields that could be useful:

```json
{
  "title": "...",
  "summary": "...",
  "keyPoints": [...],
  
  // Optional fields:
  "platform": "YouTube",
  "duration": 600,  // in seconds
  "thumbnailUrl": "https://...",
  "category": "Education",
  "author": "Channel Name",
  "publishedAt": "2024-01-15T10:00:00Z"
}
```

## Performance Requirements

- **Response Time**: < 5 seconds for short videos (< 5 min)
- **Response Time**: < 15 seconds for longer videos
- **Timeout**: 30 seconds maximum
- **Rate Limiting**: Consider implementing to prevent abuse

## Security Considerations

1. **Input Validation**: Validate URL format before processing
2. **URL Sanitization**: Prevent injection attacks
3. **CORS**: Enable CORS for mobile app requests
4. **Rate Limiting**: Implement per-user or per-IP limits
5. **Error Handling**: Don't expose internal errors to clients

## Technology Suggestions

### Video Processing
- **youtube-dl** or **yt-dlp**: For video downloads
- **FFmpeg**: For video/audio processing

### AI/NLP
- **OpenAI GPT-4**: For high-quality summaries
- **Anthropic Claude**: Alternative with good summarization
- **Whisper**: For audio transcription
- **Custom Models**: Fine-tuned summarization models

### Framework Options
- **Node.js**: Express, Fastify
- **Python**: Flask, FastAPI, Django
- **Go**: Gin, Echo
- **Any framework that can handle HTTP requests**

## Example Implementation Flow

1. **Receive Request**: Get video URL from mobile app
2. **Validate URL**: Check if URL is valid and supported
3. **Extract Content**: 
   - Download video/audio OR
   - Fetch transcript/captions if available
4. **Process with AI**:
   - Transcribe audio if needed (Whisper)
   - Generate summary (GPT-4/Claude)
   - Extract key points
5. **Format Response**: Structure data according to spec
6. **Return to Client**: Send JSON response

## Testing

### Test URLs

Provide these test cases:

1. **YouTube Video**: 
   - Input: `https://youtube.com/watch?v=dQw4w9WgXcQ`
   - Expected: Valid title, summary, key points

2. **Instagram Reel**: 
   - Input: `https://www.instagram.com/reel/...`
   - Expected: Valid response

3. **Invalid URL**: 
   - Input: `https://invalid-url.com`
   - Expected: 400 error

4. **Unsupported Platform**: 
   - Input: `https://unsupported-platform.com/video`
   - Expected: 400 error or graceful handling

## Development Checklist

- [ ] Set up backend framework
- [ ] Implement URL validation
- [ ] Add video content extraction
- [ ] Integrate AI/NLP for summarization
- [ ] Implement error handling
- [ ] Add rate limiting
- [ ] Test with real video URLs
- [ ] Deploy to production
- [ ] Provide API endpoint to frontend team
- [ ] Set up monitoring and logging

## Questions?

If you need clarification on any part of this specification, please reach out!

## Frontend Integration

Once the backend is ready, the frontend team only needs to:
1. Update the API URL in `services/api.ts`
2. Switch from mock API to real API in `app/(tabs)/index.tsx`
3. Test the integration

That's it! The app is already structured to work with this API.

