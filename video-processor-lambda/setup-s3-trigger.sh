#!/bin/bash

# Setup S3 Event Notification to trigger Lambda function
# This automatically processes videos when uploaded to S3

set -e

# Configuration
BUCKET_NAME="${S3_BUCKET_NAME:-project-r-video-uploads}"
FUNCTION_NAME="${AWS_LAMBDA_FUNCTION_NAME:-video-processor}"
AWS_REGION="${AWS_REGION:-us-east-1}"

echo "Setting up S3 event notification for Lambda..."
echo "Bucket: $BUCKET_NAME"
echo "Lambda Function: $FUNCTION_NAME"
echo "Region: $AWS_REGION"
echo ""

# Get Lambda function ARN
echo "Getting Lambda function ARN..."
FUNCTION_ARN=$(aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query 'Configuration.FunctionArn' \
  --output text)

if [ -z "$FUNCTION_ARN" ]; then
  echo "Error: Could not find Lambda function: $FUNCTION_NAME"
  exit 1
fi

echo "Lambda ARN: $FUNCTION_ARN"
echo ""

# Check if notification configuration already exists
echo "Checking existing notification configuration..."
EXISTING_CONFIG=$(aws s3api get-bucket-notification-configuration \
  --bucket "$BUCKET_NAME" \
  --region "$AWS_REGION" 2>/dev/null || echo "{}")

# Create notification configuration
echo "Creating S3 event notification configuration..."

# Create notification configuration JSON
NOTIFICATION_CONFIG=$(cat <<EOF
{
  "LambdaFunctionConfigurations": [
    {
      "Id": "video-processor-trigger",
      "LambdaFunctionArn": "$FUNCTION_ARN",
      "Events": ["s3:ObjectCreated:*"],
      "Filter": {
        "Key": {
          "FilterRules": [
            {
              "Name": "prefix",
              "Value": "uploads/"
            },
            {
              "Name": "suffix",
              "Value": ".mp4"
            }
          ]
        }
      }
    }
  ]
}
EOF
)

# Save to temp file
TEMP_FILE=$(mktemp)
echo "$NOTIFICATION_CONFIG" > "$TEMP_FILE"

# Apply notification configuration
echo "Applying notification configuration..."
aws s3api put-bucket-notification-configuration \
  --bucket "$BUCKET_NAME" \
  --notification-configuration "file://$TEMP_FILE" \
  --region "$AWS_REGION"

rm "$TEMP_FILE"

echo ""
echo "✅ S3 event notification configured successfully!"
echo ""
echo "Configuration:"
echo "  - Bucket: $BUCKET_NAME"
echo "  - Prefix: uploads/"
echo "  - Suffix: .mp4"
echo "  - Event: s3:ObjectCreated:*"
echo "  - Lambda: $FUNCTION_NAME"
echo ""
echo "The Lambda function will now automatically process videos uploaded to:"
echo "  s3://$BUCKET_NAME/uploads/*.mp4"
echo ""
echo "Note: Make sure Lambda execution role has permission to be invoked by S3:"
echo "  aws lambda add-permission \\"
echo "    --function-name $FUNCTION_NAME \\"
echo "    --statement-id s3-trigger-permission \\"
echo "    --action lambda:InvokeFunction \\"
echo "    --principal s3.amazonaws.com \\"
echo "    --source-arn arn:aws:s3:::$BUCKET_NAME \\"
echo "    --region $AWS_REGION"

