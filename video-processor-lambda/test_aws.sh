#!/bin/bash

# Quick AWS Lambda test script

echo "🧪 Testing Lambda Function on AWS"
echo "===================================="
echo ""

FUNCTION_NAME=${1:-video-processor}
REGION=${2:-us-east-1}

echo "Function: $FUNCTION_NAME"
echo "Region: $REGION"
echo ""

# Check if function exists
echo "🔍 Checking if function exists..."
if ! aws lambda get-function --function-name $FUNCTION_NAME --region $REGION > /dev/null 2>&1; then
    echo "❌ Function '$FUNCTION_NAME' not found in region $REGION"
    echo "   Please deploy the function first: ./deploy.sh"
    exit 1
fi

echo "✅ Function exists"
echo ""

# Check environment variables
echo "🔍 Checking environment variables..."
API_KEY=$(aws lambda get-function-configuration \
  --function-name $FUNCTION_NAME \
  --region $REGION \
  --query 'Environment.Variables.OPENAI_API_KEY' \
  --output text)

if [ "$API_KEY" = "None" ] || [ -z "$API_KEY" ]; then
    echo "❌ OPENAI_API_KEY not set in Lambda environment variables"
    echo "   Please set it:"
    echo "   aws lambda update-function-configuration \\"
    echo "     --function-name $FUNCTION_NAME \\"
    echo "     --environment Variables=\"{OPENAI_API_KEY=sk-your-key-here}\""
    exit 1
fi

echo "✅ OPENAI_API_KEY is configured"
echo ""

# Run tests
echo "🧪 Test 1: Short video (fast test)..."
aws lambda invoke \
  --function-name $FUNCTION_NAME \
  --region $REGION \
  --payload file://test_events/test_short_video.json \
  response.json > /dev/null

if [ $? -eq 0 ]; then
    echo "✅ Test 1 PASSED"
    echo "Response:"
    cat response.json | jq '.body | fromjson | {title, summary, keyPointsCount: (.keyPoints | length)}'
else
    echo "❌ Test 1 FAILED"
    cat response.json
fi

echo ""
echo "📊 CloudWatch Logs (last 5 minutes):"
aws logs tail /aws/lambda/$FUNCTION_NAME --since 5m --region $REGION 2>/dev/null || echo "No recent logs"

echo ""
echo "✅ Testing complete!"
echo ""
echo "💡 Tips:"
echo "  - View full response: cat response.json | jq"
echo "  - Follow logs: aws logs tail /aws/lambda/$FUNCTION_NAME --follow"
echo "  - Test more: aws lambda invoke --function-name $FUNCTION_NAME --payload file://test_events/test_audio_only.json response2.json"

