@echo off
REM Setup S3 Event Notification to trigger Lambda function
REM This automatically processes videos when uploaded to S3

setlocal enabledelayedexpansion

REM Configuration
if "%S3_BUCKET_NAME%"=="" set S3_BUCKET_NAME=project-r-video-uploads
if "%AWS_LAMBDA_FUNCTION_NAME%"=="" set AWS_LAMBDA_FUNCTION_NAME=video-processor
if "%AWS_REGION%"=="" set AWS_REGION=us-east-1

echo Setting up S3 event notification for Lambda...
echo Bucket: %S3_BUCKET_NAME%
echo Lambda Function: %AWS_LAMBDA_FUNCTION_NAME%
echo Region: %AWS_REGION%
echo.

REM Get Lambda function ARN
echo Getting Lambda function ARN...
for /f "tokens=*" %%i in ('aws lambda get-function --function-name "%AWS_LAMBDA_FUNCTION_NAME%" --region "%AWS_REGION%" --query "Configuration.FunctionArn" --output text') do set FUNCTION_ARN=%%i

if "!FUNCTION_ARN!"=="" (
    echo Error: Could not find Lambda function: %AWS_LAMBDA_FUNCTION_NAME%
    exit /b 1
)

echo Lambda ARN: !FUNCTION_ARN!
echo.

REM Create notification configuration JSON
echo Creating notification configuration...
(
echo {
echo   "LambdaFunctionConfigurations": [
echo     {
echo       "Id": "video-processor-trigger",
echo       "LambdaFunctionArn": "!FUNCTION_ARN!",
echo       "Events": ["s3:ObjectCreated:*"],
echo       "Filter": {
echo         "Key": {
echo           "FilterRules": [
echo             {
echo               "Name": "prefix",
echo               "Value": "uploads/"
echo             },
echo             {
echo               "Name": "suffix",
echo               "Value": ".mp4"
echo             }
echo           ]
echo         }
echo       }
echo     }
echo   ]
echo }
) > notification-config.json

REM Apply notification configuration
echo Applying notification configuration...
aws s3api put-bucket-notification-configuration --bucket "%S3_BUCKET_NAME%" --notification-configuration file://notification-config.json --region "%AWS_REGION%"

del notification-config.json

echo.
echo ✅ S3 event notification configured successfully!
echo.
echo Configuration:
echo   - Bucket: %S3_BUCKET_NAME%
echo   - Prefix: uploads/
echo   - Suffix: .mp4
echo   - Event: s3:ObjectCreated:*
echo   - Lambda: %AWS_LAMBDA_FUNCTION_NAME%
echo.
echo The Lambda function will now automatically process videos uploaded to:
echo   s3://%S3_BUCKET_NAME%/uploads/*.mp4
echo.
echo Note: Make sure Lambda execution role has permission to be invoked by S3:
echo   aws lambda add-permission ^
echo     --function-name %AWS_LAMBDA_FUNCTION_NAME% ^
echo     --statement-id s3-trigger-permission ^
echo     --action lambda:InvokeFunction ^
echo     --principal s3.amazonaws.com ^
echo     --source-arn arn:aws:s3:::%S3_BUCKET_NAME% ^
echo     --region %AWS_REGION%

endlocal

