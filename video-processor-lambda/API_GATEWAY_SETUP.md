# API Gateway Setup for Async Processing

## Problem

If you're getting call stack errors when checking job status, it's likely because the `/status` endpoint isn't configured in API Gateway.

## Solution: Add GET /status Route

You need to add a **GET /status** route to your API Gateway that points to the same Lambda function.

### Option 1: Using AWS Console (Easiest)

1. **Go to API Gateway Console**
   - Navigate to: https://console.aws.amazon.com/apigateway
   - Select your API (the one with ID `31awa9l9ba`)

2. **Create /status Resource**
   - Click on your API
   - Click "Actions" → "Create Resource"
   - Resource Name: `status`
   - Resource Path: `/status`
   - Click "Create Resource"

3. **Create GET Method**
   - Select the `/status` resource
   - Click "Actions" → "Create Method"
   - Select `GET` from dropdown
   - Click the checkmark
   - Integration type: Lambda Function
   - Lambda Function: `video-processor` (or your function name)
   - Click "Save"
   - Click "OK" when prompted to give API Gateway permission

4. **Enable Query String Parameters**
   - Click on the GET method
   - Click "Method Request"
   - Expand "URL Query String Parameters"
   - Click "Add query string"
   - Name: `jobId`
   - Required: ✓ (checked)
   - Click the checkmark
   - Click "Save"

5. **Deploy API**
   - Click "Actions" → "Deploy API"
   - Deployment stage: `Prod` (or your stage name)
   - Click "Deploy"

### Option 2: Using AWS CLI

```bash
# Get your API ID (from your API Gateway URL)
API_ID="31awa9l9ba"  # Replace with your actual API ID
REGION="us-east-1"
STAGE="Prod"

# Get root resource ID
ROOT_RESOURCE_ID=$(aws apigateway get-resources \
  --rest-api-id $API_ID \
  --region $REGION \
  --query 'items[?path==`/`].id' \
  --output text)

echo "Root resource ID: $ROOT_RESOURCE_ID"

# Create /status resource
STATUS_RESOURCE_ID=$(aws apigateway create-resource \
  --rest-api-id $API_ID \
  --parent-id $ROOT_RESOURCE_ID \
  --path-part status \
  --region $REGION \
  --query 'id' \
  --output text)

echo "Status resource ID: $STATUS_RESOURCE_ID"

# Create GET method
aws apigateway put-method \
  --rest-api-id $API_ID \
  --resource-id $STATUS_RESOURCE_ID \
  --http-method GET \
  --authorization-type NONE \
  --region $REGION

# Set up Lambda integration
aws apigateway put-integration \
  --rest-api-id $API_ID \
  --resource-id $STATUS_RESOURCE_ID \
  --http-method GET \
  --type AWS_PROXY \
  --integration-http-method POST \
  --uri "arn:aws:apigateway:${REGION}:lambda:path/2015-03-31/functions/arn:aws:lambda:${REGION}:$(aws sts get-caller-identity --query Account --output text):function:video-processor/invocations" \
  --region $REGION

# Add query string parameter
aws apigateway put-method-request \
  --rest-api-id $API_ID \
  --resource-id $STATUS_RESOURCE_ID \
  --http-method GET \
  --request-parameters "method.request.querystring.jobId=true" \
  --region $REGION

# Grant API Gateway permission to invoke Lambda
aws lambda add-permission \
  --function-name video-processor \
  --statement-id apigateway-status-get \
  --action lambda:InvokeFunction \
  --principal apigateway.amazonaws.com \
  --source-arn "arn:aws:execute-api:${REGION}:$(aws sts get-caller-identity --query Account --output text):${API_ID}/*/GET/status" \
  --region $REGION

# Deploy to stage
aws apigateway create-deployment \
  --rest-api-id $API_ID \
  --stage-name $STAGE \
  --region $REGION

echo "✅ API Gateway /status endpoint configured!"
```

## Verify Setup

Test the endpoint:

```bash
# Replace JOB_ID with an actual job ID from a previous request
curl "https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod/status?jobId=YOUR_JOB_ID"
```

Expected response:
```json
{
  "jobId": "xxx",
  "status": "processing",
  "createdAt": "...",
  "updatedAt": "..."
}
```

## Troubleshooting

### Error: "Missing 'jobId' parameter"
- Make sure query string parameter `jobId` is configured in API Gateway
- Check that the request includes `?jobId=xxx` in the URL

### Error: 404 Not Found
- Verify the `/status` resource exists in API Gateway
- Check that the API is deployed to the correct stage
- Verify the API Gateway URL matches your frontend configuration

### Error: 500 Internal Server Error
- Check CloudWatch Logs for Lambda errors
- Verify DynamoDB table exists and Lambda has permissions
- Check Lambda environment variable `DYNAMODB_TABLE_NAME` is set

### Error: "Job not found"
- This is normal if the job ID doesn't exist in DynamoDB
- Check that the job was created successfully (check DynamoDB table)
- Verify the jobId matches exactly (case-sensitive)

