@echo off
REM Video Processor Lambda Deployment Script for Windows
REM Builds Docker image and pushes to ECR

setlocal enabledelayedexpansion

REM Configuration
set AWS_REGION=us-east-1
set AWS_ACCOUNT_ID=590183960846
set ECR_REPO_NAME=project-r
set IMAGE_NAME=project-r
set FUNCTION_NAME=video-processor

REM Colors (Windows 10+)
set "GREEN=[92m"
set "YELLOW=[93m"
set "RED=[91m"
set "NC=[0m"

echo.
echo %GREEN%Video Processor Lambda Deployment%NC%
echo ======================================
echo.

REM Check if AWS CLI is installed
where aws >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: AWS CLI not found. Please install AWS CLI first.%NC%
    pause
    exit /b 1
)

REM Check if Docker is installed
where docker >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: Docker not found. Please install Docker Desktop first.%NC%
    pause
    exit /b 1
)

REM Check if OpenAI API key is set
if "%OPENAI_API_KEY%"=="" (
    echo %YELLOW%Warning: OPENAI_API_KEY environment variable not set%NC%
    echo This will be set during Lambda function update
    echo.
)

REM Step 1: Login to ECR
echo %YELLOW%Step 1: Logging in to ECR...%NC%
aws ecr get-login-password --region %AWS_REGION% | docker login --username AWS --password-stdin %AWS_ACCOUNT_ID%.dkr.ecr.%AWS_REGION%.amazonaws.com
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: Failed to login to ECR%NC%
    pause
    exit /b 1
)
echo %GREEN%✓ Logged in to ECR%NC%
echo.

REM Step 2: Build Docker image
echo %YELLOW%Step 2: Building Docker image...%NC%
docker build -t %IMAGE_NAME%:latest .
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: Docker build failed%NC%
    pause
    exit /b 1
)
echo %GREEN%✓ Docker image built successfully%NC%
echo.

REM Step 3: Tag image
echo %YELLOW%Step 3: Tagging image...%NC%
docker tag %IMAGE_NAME%:latest %AWS_ACCOUNT_ID%.dkr.ecr.%AWS_REGION%.amazonaws.com/%ECR_REPO_NAME%:latest
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: Docker tag failed%NC%
    pause
    exit /b 1
)
echo %GREEN%✓ Image tagged%NC%
echo.

REM Step 4: Push to ECR
echo %YELLOW%Step 4: Pushing image to ECR...%NC%
docker push %AWS_ACCOUNT_ID%.dkr.ecr.%AWS_REGION%.amazonaws.com/%ECR_REPO_NAME%:latest
if %ERRORLEVEL% NEQ 0 (
    echo %RED%Error: Docker push failed%NC%
    pause
    exit /b 1
)
echo %GREEN%✓ Image pushed to ECR%NC%
echo.

REM Step 5: Update Lambda function (if it exists)
echo %YELLOW%Step 5: Updating Lambda function...%NC%
aws lambda get-function --function-name %FUNCTION_NAME% --region %AWS_REGION% >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo Updating existing Lambda function...
    aws lambda update-function-code --function-name %FUNCTION_NAME% --image-uri %AWS_ACCOUNT_ID%.dkr.ecr.%AWS_REGION%.amazonaws.com/%ECR_REPO_NAME%:latest --region %AWS_REGION%
    if %ERRORLEVEL% EQU 0 (
        echo %GREEN%✓ Lambda function code updated%NC%
        
        REM Update environment variables if OPENAI_API_KEY is set
        if NOT "%OPENAI_API_KEY%"=="" (
            echo Updating environment variables...
            aws lambda update-function-configuration --function-name %FUNCTION_NAME% --environment Variables="{OPENAI_API_KEY=%OPENAI_API_KEY%,S3_BUCKET_NAME=project-r-video-uploads,S3_REGION=%AWS_REGION%}" --region %AWS_REGION%
            echo %GREEN%✓ Environment variables updated%NC%
        )
    ) else (
        echo %YELLOW%Warning: Failed to update Lambda function. You may need to update it manually.%NC%
    )
) else (
    echo %YELLOW%Lambda function '%FUNCTION_NAME%' not found. Skipping update.%NC%
    echo You may need to create it manually or use the deploy.sh script.
)
echo.

echo %GREEN%✅ Deployment complete!%NC%
echo.
echo Image URI: %AWS_ACCOUNT_ID%.dkr.ecr.%AWS_REGION%.amazonaws.com/%ECR_REPO_NAME%:latest
echo.
echo Next steps:
echo   1. Verify the Lambda function is updated
echo   2. Test the function with a test event
echo   3. Check CloudWatch logs for any errors
echo.

pause

