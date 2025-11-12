# Video Tags Feature 🏷️

Automatically generated tags for video search and discovery.

## Overview

GPT-4o analyzes video content (transcript, visual analysis, OCR text) and generates 5-10 relevant tags for each video. These tags are used for searching and filtering videos in your application.

## How Tags Are Generated

Tags are automatically generated during video processing and include:

- **Main topics/subjects** covered in the video
- **Tools, apps, or technologies** mentioned or shown
- **Skills or concepts** taught or discussed
- **Categories or genres** (e.g., tutorial, review, demo)
- **Key terms** from the content

## Tag Format

Tags are normalized to ensure consistency:

- **Lowercase** - All tags are converted to lowercase
- **Hyphenated** - Multi-word tags use hyphens (e.g., "machine-learning")
- **Alphanumeric only** - Special characters removed (except hyphens)
- **Max length** - 30 characters per tag
- **Max count** - Up to 15 tags per video

### Examples

**Input from GPT-4o:**
```json
{
  "tags": ["React", "JavaScript", "Web Development", "Tutorial", "Frontend"]
}
```

**Normalized output:**
```json
{
  "tags": ["react", "javascript", "web-development", "tutorial", "frontend"]
}
```

## API Response

Tags are included in the video processing result:

```json
{
  "jobId": "uuid",
  "status": "completed",
  "result": {
    "title": "How to Build a React App",
    "summary": "This tutorial shows...",
    "keyPoints": ["Step 1", "Step 2"],
    "tags": ["react", "javascript", "tutorial", "web-development", "frontend"],
    "thumbnails": [...],
    "orientation": "horizontal",
    "isScreenRecording": true
  }
}
```

## Searching by Tags

### Frontend Implementation

You can search videos by tags in your frontend:

```typescript
// Example: Search videos by tag
const searchVideosByTag = async (tag: string) => {
  const response = await fetch('/api/videos/status');
  const data = await response.json();
  
  // Filter videos that contain the tag
  const filteredVideos = data.jobs
    .filter(job => job.status === 'completed')
    .filter(job => {
      const tags = job.result?.tags || [];
      return tags.some(t => t.includes(tag.toLowerCase()));
    });
  
  return filteredVideos;
};

// Example: Get all unique tags
const getAllTags = (jobs: any[]) => {
  const tagSet = new Set<string>();
  jobs
    .filter(job => job.status === 'completed')
    .forEach(job => {
      const tags = job.result?.tags || [];
      tags.forEach(tag => tagSet.add(tag));
    });
  return Array.from(tagSet).sort();
};
```

### DynamoDB Query (Advanced)

If you want to add a Global Secondary Index (GSI) for tag-based queries:

```bash
# Create GSI for tags
aws dynamodb update-table \
  --table-name video-processing-jobs \
  --attribute-definitions \
    AttributeName=tags,AttributeType=SS \
  --global-secondary-index-updates \
    "[{
      \"Create\": {
        \"IndexName\": \"tags-index\",
        \"KeySchema\": [{\"AttributeName\": \"tags\", \"KeyType\": \"HASH\"}],
        \"Projection\": {\"ProjectionType\": \"ALL\"},
        \"ProvisionedThroughput\": {\"ReadCapacityUnits\": 5, \"WriteCapacityUnits\": 5}
      }
    }]"
```

**Note:** DynamoDB doesn't natively support array contains queries efficiently. Consider:
1. **Scan with filter** (works but slower for large datasets)
2. **GSI with tag as key** (requires denormalization - one item per tag)
3. **Elasticsearch/OpenSearch** (better for full-text search)

## Tag Examples

### Tutorial Videos
- `tutorial`, `how-to`, `step-by-step`, `guide`, `walkthrough`

### Technology Videos
- `react`, `javascript`, `python`, `nodejs`, `aws`, `docker`

### Skill-Based Videos
- `programming`, `design`, `cooking`, `photography`, `music`

### Category Tags
- `review`, `demo`, `explainer`, `interview`, `documentary`

## Customization

### Adjusting Tag Count

To change the number of tags generated, modify the prompt in `generate_summary_and_keypoints()`:

```python
# Change from "5-10 relevant tags" to "10-15 relevant tags"
prompt = f"""
...
3. 10-15 relevant tags for searching...
...
"""
```

### Tag Filtering

To filter tags before saving:

```python
# In generate_summary_and_keypoints()
# Add custom filtering logic
filtered_tags = [tag for tag in normalized_tags if tag not in ['common', 'video']]
```

### Tag Categories

To categorize tags, you can add metadata:

```python
return {
    'title': result.get('title'),
    'summary': result.get('summary'),
    'keyPoints': result.get('keyPoints'),
    'tags': normalized_tags,
    'tagCategories': {
        'topics': [tag for tag in normalized_tags if ...],
        'tools': [tag for tag in normalized_tags if ...],
        'skills': [tag for tag in normalized_tags if ...]
    }
}
```

## Testing

### Check Tags in Response

```bash
# Process a video
curl -X POST https://your-api/process \
  -d '{"link": "s3://bucket/video.mp4"}'

# Get job status
curl https://your-api/status?jobId=YOUR_JOB_ID

# Check tags in response
# Look for: "tags": ["tag1", "tag2", ...]
```

### Verify Tag Generation

Check CloudWatch logs for:
```
"Summary generated: X chars, Y points, Z tags"
```

## Best Practices

1. **Use lowercase** - Always convert search queries to lowercase
2. **Handle missing tags** - Some videos may have empty tags array
3. **Fuzzy matching** - Consider partial matches (e.g., "react" matches "react-native")
4. **Tag suggestions** - Show popular tags to users
5. **Tag autocomplete** - Use tags for search autocomplete

## Troubleshooting

### No Tags Generated

**Possible causes:**
- GPT-4o didn't include tags in response
- Tags were filtered out during normalization
- Video content was insufficient

**Solution:**
- Check CloudWatch logs for tag generation
- Verify GPT-4o response includes tags field
- Check tag normalization logic

### Tags Too Generic

**Solution:**
- Update prompt to request more specific tags
- Add examples of desired tag format
- Filter out generic tags (e.g., "video", "content")

### Tags Not Searchable

**Solution:**
- Ensure tags are saved in DynamoDB result
- Verify frontend reads tags from result
- Check tag format matches search logic

## Related Files

- `lambda_function.py` - Tag generation logic (`generate_summary_and_keypoints()`)
- Frontend search implementation (to be added)

