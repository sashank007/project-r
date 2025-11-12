@echo off
setlocal

REM Setup S3 bucket policy to allow public read access to thumbnails folder

set AWS_REGION=us-east-1
set BUCKET_NAME=project-r-video-uploads

echo 🔧 Setting up public read access for thumbnails folder
echo =====================================================
echo.

REM Step 1: Create bucket policy JSON file
echo Step 1: Creating bucket policy...
(
echo {
echo   "Version": "2012-10-17",
echo   "Statement": [
echo     {
echo       "Sid": "PublicReadThumbnails",
echo       "Effect": "Allow",
echo       "Principal": "*",
echo       "Action": "s3:GetObject",
echo       "Resource": "arn:aws:s3:::%BUCKET_NAME%/thumbnails/*"
echo     }
echo   ]
echo }
) > thumbnail-bucket-policy.json

echo ✓ Bucket policy created: thumbnail-bucket-policy.json
echo.

REM Step 2: Apply bucket policy
echo Step 2: Applying bucket policy to S3 bucket...
aws s3api put-bucket-policy --bucket %BUCKET_NAME% --policy file://thumbnail-bucket-policy.json --region %AWS_REGION%

if %errorlevel% equ 0 (
    echo ✓ Bucket policy applied successfully
) else (
    echo ❌ ERROR: Failed to apply bucket policy
    echo Make sure you have permissions to modify bucket policies
    exit /b 1
)

echo.

REM Step 3: Disable block public access for ACLs (required for public access)
echo Step 3: Configuring block public access settings...
echo.
echo WARNING: This will allow public read access to the thumbnails folder.
echo Press Ctrl+C to cancel, or press any key to continue...
pause >nul

aws s3api put-public-access-block ^
    --bucket %BUCKET_NAME% ^
    --public-access-block-configuration ^
    "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false" ^
    --region %AWS_REGION%

if %errorlevel% equ 0 (
    echo ✓ Public access block configuration updated
) else (
    echo ❌ ERROR: Failed to update public access block settings
    echo You may need to do this manually in the AWS Console
    echo.
    echo Manual steps:
    echo 1. Go to S3 Console → %BUCKET_NAME% bucket
    echo 2. Permissions tab → Edit Block public access
    echo 3. Uncheck "Block public access to buckets and objects granted through new access control lists (ACLs)"
    echo 4. Save changes
)

echo.

REM Cleanup
del thumbnail-bucket-policy.json 2>nul

echo ✅ Setup complete!
echo.
echo Thumbnails in the 'thumbnails/' folder are now publicly readable.
echo Direct S3 URLs will work: https://%BUCKET_NAME%.s3.%AWS_REGION%.amazonaws.com/thumbnails/*
echo.
echo Note: Only the thumbnails folder is public. Other files in the bucket remain private.
echo.

endlocal

