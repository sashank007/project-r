@echo off
setlocal

REM Quick verification script for async processing setup

set API_URL=https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod
set TEST_S3_URL=s3://project-r-video-uploads/test.mp4

echo ✅ Verifying Async Processing Setup
echo ====================================
echo.

echo Step 1: Testing /process endpoint...
curl -X POST "%API_URL%/process" ^
    -H "Content-Type: application/json" ^
    -d "{\"link\": \"%TEST_S3_URL%\"}" ^
    -w "\nHTTP Status: %%{http_code}\n" ^
    -o process-response.json 2>nul

if %errorlevel% neq 0 (
    echo ❌ Failed to call /process endpoint
    exit /b 1
)

type process-response.json
echo.

REM Extract jobId
for /f "tokens=*" %%i in ('powershell -Command "try { (Get-Content process-response.json | ConvertFrom-Json).jobId } catch { '' }"') do set JOB_ID=%%i

if "%JOB_ID%"=="" (
    echo ❌ No jobId in response - check if async processing is enabled
    type process-response.json
    exit /b 1
)

echo ✓ Job submitted successfully
echo Job ID: %JOB_ID%
echo.

echo Step 2: Testing /status endpoint...
curl -s "%API_URL%/status?jobId=%JOB_ID%" ^
    -w "\nHTTP Status: %%{http_code}\n" ^
    -o status-response.json 2>nul

if %errorlevel% neq 0 (
    echo ❌ Failed to call /status endpoint
    exit /b 1
)

type status-response.json
echo.

REM Check if status endpoint works
for /f "tokens=*" %%i in ('powershell -Command "try { (Get-Content status-response.json | ConvertFrom-Json).status } catch { 'error' }"') do set STATUS=%%i

if "%STATUS%"=="error" (
    echo ❌ Status endpoint returned invalid response
    type status-response.json
    exit /b 1
)

echo ✓ Status endpoint working!
echo Current status: %STATUS%
echo.

echo Step 3: Checking DynamoDB table...
aws dynamodb get-item ^
    --table-name video-processing-jobs ^
    --key "{\"jobId\": {\"S\": \"%JOB_ID%\"}}" ^
    --region us-east-1 ^
    -o json 2>nul | findstr /C:"jobId" >nul

if %errorlevel% equ 0 (
    echo ✓ Job found in DynamoDB
) else (
    echo ⚠ Job not found in DynamoDB yet (may take a moment)
)

echo.
echo ✅ Setup Verification Complete!
echo.
echo Next: Test from your mobile app - the async processing should work now.
echo.

REM Cleanup
del process-response.json status-response.json 2>nul

endlocal

