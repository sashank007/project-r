@echo off
setlocal

REM Test async video processing

set API_URL=https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod
set TEST_S3_URL=s3://project-r-video-uploads/test-video.mp4

echo 🧪 Testing Async Video Processing
echo ==================================

echo.
echo Step 1: Submitting video for processing...
echo POST %API_URL%/process
echo Body: {"link": "%TEST_S3_URL%"}

curl -X POST "%API_URL%/process" ^
    -H "Content-Type: application/json" ^
    -d "{\"link\": \"%TEST_S3_URL%\"}" ^
    -o submit-response.json

if %errorlevel% neq 0 (
    echo ❌ Failed to submit job
    exit /b 1
)

echo ✓ Job submitted
type submit-response.json

REM Extract jobId from response
for /f "tokens=*" %%i in ('powershell -Command "(Get-Content submit-response.json | ConvertFrom-Json).jobId"') do set JOB_ID=%%i

if "%JOB_ID%"=="" (
    echo ❌ No jobId in response
    type submit-response.json
    exit /b 1
)

echo.
echo Job ID: %JOB_ID%
echo.

REM Step 2: Poll for status
echo Step 2: Polling for job status...
echo GET %API_URL%/status?jobId=%JOB_ID%
echo.

set ATTEMPTS=0
set MAX_ATTEMPTS=30

:POLL_LOOP
set /a ATTEMPTS+=1

if %ATTEMPTS% gtr %MAX_ATTEMPTS% (
    echo ❌ Timeout: Job did not complete within %MAX_ATTEMPTS% attempts
    exit /b 1
)

echo [Attempt %ATTEMPTS%/%MAX_ATTEMPTS%] Checking status...

curl -s "%API_URL%/status?jobId=%JOB_ID%" -o status-response.json

for /f "tokens=*" %%i in ('powershell -Command "(Get-Content status-response.json | ConvertFrom-Json).status"') do set STATUS=%%i

echo Status: %STATUS%

if "%STATUS%"=="completed" (
    echo.
    echo ✅ Job completed successfully!
    echo.
    echo Result:
    type status-response.json
    del submit-response.json status-response.json 2>nul
    exit /b 0
)

if "%STATUS%"=="failed" (
    echo.
    echo ❌ Job failed!
    type status-response.json
    del submit-response.json status-response.json 2>nul
    exit /b 1
)

REM Wait 2 seconds before next poll
timeout /t 2 /nobreak > nul
goto POLL_LOOP

