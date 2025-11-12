@echo off
setlocal

REM Setup DynamoDB and Lambda permissions for async processing

set AWS_REGION=us-east-1
set FUNCTION_NAME=video-processor
set ROLE_NAME=%FUNCTION_NAME%-role
set TABLE_NAME=video-processing-jobs

echo 🔧 Setting up DynamoDB and Lambda permissions
echo ==============================================

REM Step 1: Verify DynamoDB table exists
echo.
echo Step 1: Verifying DynamoDB table...
aws dynamodb describe-table --table-name %TABLE_NAME% --region %AWS_REGION% > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ ERROR: DynamoDB table '%TABLE_NAME%' not found!
    echo Please create it first:
    echo   aws dynamodb create-table --table-name %TABLE_NAME% --attribute-definitions AttributeName=jobId,AttributeType=S --key-schema AttributeName=jobId,KeyType=HASH --billing-mode PAY_PER_REQUEST --region %AWS_REGION%
    exit /b 1
) else (
    echo ✓ DynamoDB table '%TABLE_NAME%' exists
)

REM Step 2: Get AWS Account ID
for /f "delims=" %%i in ('aws sts get-caller-identity --query Account --output text') do set AWS_ACCOUNT_ID=%%i
echo ✓ AWS Account ID: %AWS_ACCOUNT_ID%

REM Step 3: Create DynamoDB policy
echo.
echo Step 2: Creating DynamoDB policy...
(
echo {
echo   "Version": "2012-10-17",
echo   "Statement": [
echo     {
echo       "Effect": "Allow",
echo       "Action": [
echo         "dynamodb:PutItem",
echo         "dynamodb:GetItem",
echo         "dynamodb:UpdateItem"
echo       ],
echo       "Resource": "arn:aws:dynamodb:%AWS_REGION%:%AWS_ACCOUNT_ID%:table/%TABLE_NAME%"
echo     }
echo   ]
echo }
) > dynamodb-policy.json

REM Step 4: Attach DynamoDB policy to Lambda role
echo.
echo Step 3: Attaching DynamoDB policy to Lambda role...
aws iam put-role-policy ^
    --role-name %ROLE_NAME% ^
    --policy-name DynamoDBVideoJobsPolicy ^
    --policy-document file://dynamodb-policy.json ^
    --region %AWS_REGION%

if %errorlevel% equ 0 (
    echo ✓ DynamoDB policy attached
) else (
    echo ❌ ERROR: Failed to attach DynamoDB policy
    echo Make sure the role '%ROLE_NAME%' exists
    exit /b 1
)

REM Step 5: Create Lambda invoke policy
echo.
echo Step 4: Creating Lambda invoke policy...
(
echo {
echo   "Version": "2012-10-17",
echo   "Statement": [
echo     {
echo       "Effect": "Allow",
echo       "Action": [
echo         "lambda:InvokeFunction"
echo       ],
echo       "Resource": "arn:aws:lambda:%AWS_REGION%:%AWS_ACCOUNT_ID%:function:%FUNCTION_NAME%"
echo     }
echo   ]
echo }
) > lambda-invoke-policy.json

REM Step 6: Attach Lambda invoke policy
echo.
echo Step 5: Attaching Lambda invoke policy...
aws iam put-role-policy ^
    --role-name %ROLE_NAME% ^
    --policy-name LambdaInvokeSelfPolicy ^
    --policy-document file://lambda-invoke-policy.json ^
    --region %AWS_REGION%

if %errorlevel% equ 0 (
    echo ✓ Lambda invoke policy attached
) else (
    echo ❌ ERROR: Failed to attach Lambda invoke policy
    exit /b 1
)

REM Step 7: Update Lambda environment variables
echo.
echo Step 6: Updating Lambda environment variables...
aws lambda get-function-configuration --function-name %FUNCTION_NAME% --region %AWS_REGION% > function-config.json 2>nul

REM Extract existing environment variables
for /f "tokens=*" %%a in ('powershell -Command "(Get-Content function-config.json | ConvertFrom-Json).Environment.Variables | ConvertTo-Json -Compress"') do set EXISTING_ENV=%%a

if "%EXISTING_ENV%"=="" (
    echo Getting existing environment variables...
    REM If no existing vars, create new ones
    set ENV_VARS="{DYNAMODB_TABLE_NAME=%TABLE_NAME%}"
) else (
    echo Updating environment variables...
    REM Note: This is a simplified version - you may need to manually update via AWS Console
    echo Please manually add DYNAMODB_TABLE_NAME=%TABLE_NAME% to Lambda environment variables
    echo Or run:
    echo   aws lambda update-function-configuration --function-name %FUNCTION_NAME% --environment Variables="{DYNAMODB_TABLE_NAME=%TABLE_NAME%,S3_BUCKET_NAME=project-r-video-uploads,S3_REGION=%AWS_REGION%,OPENAI_API_KEY=your_key}" --region %AWS_REGION%
)

REM Cleanup temp files
del dynamodb-policy.json lambda-invoke-policy.json function-config.json 2>nul

echo.
echo ✅ Setup complete!
echo.
echo Next steps:
echo   1. Update Lambda environment variable DYNAMODB_TABLE_NAME=%TABLE_NAME%
echo   2. Test the async processing endpoint
echo   3. Monitor CloudWatch Logs for processing status
echo.
echo To update environment variable manually:
echo   aws lambda update-function-configuration ^
echo     --function-name %FUNCTION_NAME% ^
echo     --environment Variables="{DYNAMODB_TABLE_NAME=%TABLE_NAME%,S3_BUCKET_NAME=project-r-video-uploads,S3_REGION=%AWS_REGION%,OPENAI_API_KEY=your_key}" ^
echo     --region %AWS_REGION%
echo.

endlocal

