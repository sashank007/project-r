#!/bin/bash

# Video Processor Lambda Deployment Script
# This script builds and deploys the Lambda function to AWS

set -e

# Configuration
AWS_REGION=${AWS_REGION:-us-east-1}
FUNCTION_NAME=${FUNCTION_NAME:-video-processor}
ECR_REPO_NAME=${ECR_REPO_NAME:-video-processor-lambda}
MEMORY_SIZE=${MEMORY_SIZE:-3008}
TIMEOUT=${TIMEOUT:-300}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Video Processor Lambda Deployment${NC}"
echo "======================================"

# Check if OpenAI API key is set
if [ -z "$OPENAI_API_KEY" ]; then
    echo -e "${RED}Error: OPENAI_API_KEY environment variable not set${NC}"
    echo "Please set it: export OPENAI_API_KEY=your_key_here"
    exit 1
fi

# Get AWS account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo -e "${GREEN}✓${NC} AWS Account ID: $AWS_ACCOUNT_ID"

# Full image URI
IMAGE_URI="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPO_NAME:latest"

# Step 1: Create ECR repository if it doesn't exist
echo -e "\n${YELLOW}Step 1: Checking ECR repository...${NC}"
if ! aws ecr describe-repositories --repository-names $ECR_REPO_NAME --region $AWS_REGION > /dev/null 2>&1; then
    echo "Creating ECR repository..."
    aws ecr create-repository \
        --repository-name $ECR_REPO_NAME \
        --region $AWS_REGION \
        --image-scanning-configuration scanOnPush=true
    echo -e "${GREEN}✓${NC} ECR repository created"
else
    echo -e "${GREEN}✓${NC} ECR repository exists"
fi

# Step 2: Build Docker image
echo -e "\n${YELLOW}Step 2: Building Docker image...${NC}"
docker build -t $ECR_REPO_NAME:latest .
echo -e "${GREEN}✓${NC} Docker image built"

# Step 3: Login to ECR
echo -e "\n${YELLOW}Step 3: Logging in to ECR...${NC}"
aws ecr get-login-password --region $AWS_REGION | \
    docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com
echo -e "${GREEN}✓${NC} Logged in to ECR"

# Step 4: Tag and push image
echo -e "\n${YELLOW}Step 4: Pushing image to ECR...${NC}"
docker tag $ECR_REPO_NAME:latest $IMAGE_URI
docker push $IMAGE_URI
echo -e "${GREEN}✓${NC} Image pushed to ECR"

# Step 5: Create or update Lambda function
echo -e "\n${YELLOW}Step 5: Deploying Lambda function...${NC}"

# Check if function exists
if aws lambda get-function --function-name $FUNCTION_NAME --region $AWS_REGION > /dev/null 2>&1; then
    echo "Updating existing Lambda function..."
    aws lambda update-function-code \
        --function-name $FUNCTION_NAME \
        --image-uri $IMAGE_URI \
        --region $AWS_REGION
    
    # Wait for update to complete
    aws lambda wait function-updated \
        --function-name $FUNCTION_NAME \
        --region $AWS_REGION
    
    # Update environment variables
    aws lambda update-function-configuration \
        --function-name $FUNCTION_NAME \
        --timeout $TIMEOUT \
        --memory-size $MEMORY_SIZE \
        --environment Variables="{OPENAI_API_KEY=$OPENAI_API_KEY}" \
        --region $AWS_REGION
    
    echo -e "${GREEN}✓${NC} Lambda function updated"
else
    echo "Creating new Lambda function..."
    
    # Create execution role if needed
    ROLE_NAME="${FUNCTION_NAME}-role"
    if ! aws iam get-role --role-name $ROLE_NAME > /dev/null 2>&1; then
        echo "Creating IAM role..."
        aws iam create-role \
            --role-name $ROLE_NAME \
            --assume-role-policy-document '{
                "Version": "2012-10-17",
                "Statement": [{
                    "Effect": "Allow",
                    "Principal": {"Service": "lambda.amazonaws.com"},
                    "Action": "sts:AssumeRole"
                }]
            }'
        
        aws iam attach-role-policy \
            --role-name $ROLE_NAME \
            --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
        
        echo "Waiting for role to be ready..."
        sleep 10
    fi
    
    ROLE_ARN=$(aws iam get-role --role-name $ROLE_NAME --query 'Role.Arn' --output text)
    
    aws lambda create-function \
        --function-name $FUNCTION_NAME \
        --package-type Image \
        --code ImageUri=$IMAGE_URI \
        --role $ROLE_ARN \
        --timeout $TIMEOUT \
        --memory-size $MEMORY_SIZE \
        --environment Variables="{OPENAI_API_KEY=$OPENAI_API_KEY}" \
        --region $AWS_REGION
    
    echo -e "${GREEN}✓${NC} Lambda function created"
fi

# Step 6: Test the function
echo -e "\n${YELLOW}Step 6: Testing Lambda function...${NC}"
echo "You can test with:"
echo "  aws lambda invoke \\"
echo "    --function-name $FUNCTION_NAME \\"
echo "    --payload file://test_event.json \\"
echo "    --region $AWS_REGION \\"
echo "    response.json"

echo -e "\n${GREEN}✅ Deployment complete!${NC}"
echo "Function ARN: arn:aws:lambda:$AWS_REGION:$AWS_ACCOUNT_ID:function:$FUNCTION_NAME"
echo ""
echo "Next steps:"
echo "  1. Test the function with the command above"
echo "  2. Set up API Gateway to expose as HTTP endpoint"
echo "  3. Update your frontend API URL"

