@echo off
setlocal

REM Test the status endpoint configuration

set API_URL=https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod
set TEST_JOB_ID=test-job-123

echo 🧪 Testing Status Endpoint Configuration
echo ==========================================
echo.

echo Testing URL: %API_URL%/status?jobId=%TEST_JOB_ID%
echo.

echo Test 1: GET request with jobId...
curl -v "%API_URL%/status?jobId=%TEST_JOB_ID%" 2>&1 | findstr /C:"HTTP" /C:"403" /C:"404" /C:"200" /C:"Missing"

echo.
echo Test 2: GET request without jobId (should fail)...
curl -v "%API_URL%/status" 2>&1 | findstr /C:"HTTP" /C:"403" /C:"400" /C:"Missing"

echo.
echo Test 3: Check if route exists (OPTIONS request)...
curl -v -X OPTIONS "%API_URL%/status" 2>&1 | findstr /C:"HTTP" /C:"403" /C:"404"

echo.
echo ✅ Testing complete!
echo.
echo If you see 403 "Missing Authentication Token":
echo   1. The route doesn't exist OR
echo   2. The route exists but isn't deployed
echo.
echo If you see 404:
echo   - The route exists but method isn't configured
echo.
echo If you see 400:
echo   - Route works! Just need a valid jobId
echo.

endlocal

