# S3 Thumbnail Access Configuration

The frontend needs to access thumbnail images from S3. The Lambda function uses **direct S3 URLs**, which requires public read access to the thumbnails folder.

## Setup: Public Read Access for Thumbnails Folder

**Status**: ✅ Lambda code uses direct S3 URLs

The Lambda function generates direct S3 URLs like:
`https://project-r-video-uploads.s3.us-east-1.amazonaws.com/thumbnails/{job_id}/frame_{idx}.jpg`

To make these URLs work, you need to configure the S3 bucket to allow public read access **only** to the `thumbnails/` folder.

### Quick Setup (Automated)

Run the batch script:
```bash
setup-thumbnail-public-access.bat
```

### Manual Setup

If you prefer to use direct S3 URLs (simpler but less secure), follow these steps:

### Step 1: Update Lambda to Use Direct URLs

Change line 917-923 in `lambda_function.py` from:
```python
# Generate presigned URL
s3_url = s3_client.generate_presigned_url(...)
```

Back to:
```python
# Generate direct S3 URL
s3_url = f"https://{S3_BUCKET_NAME}.s3.{S3_REGION}.amazonaws.com/{s3_key}"
```

### Step 2: Configure S3 Bucket Policy

Add this bucket policy to allow public read access **only** to the `thumbnails/` folder:

1. Go to AWS Console → S3 → `project-r-video-uploads` bucket
2. Go to **Permissions** tab
3. Scroll to **Bucket policy**
4. Add this policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadThumbnails",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::project-r-video-uploads/thumbnails/*"
    }
  ]
}
```

### Step 3: Enable Block Public Access Override

1. In the same **Permissions** tab
2. Click **Edit** on **Block public access**
3. Uncheck **Block public access to buckets and objects granted through new access control lists (ACLs)**
4. Save changes
5. Confirm when prompted

---

## Recommendation

**Use Option 1 (Presigned URLs)** - It's already implemented and more secure. No bucket configuration needed!

If you want to switch to Option 2, you'll need to:
1. Update the Lambda code (revert presigned URL generation)
2. Configure the bucket policy as shown above
3. Redeploy Lambda

