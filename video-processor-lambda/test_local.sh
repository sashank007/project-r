#!/bin/bash

# Quick local test script for Lambda function

echo "🧪 Testing Lambda Function Locally"
echo "===================================="
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Check if OPENAI_API_KEY is set
if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ OPENAI_API_KEY environment variable is not set"
    echo "   Please run: export OPENAI_API_KEY='sk-your-key-here'"
    exit 1
fi

echo "✅ Docker is running"
echo "✅ OPENAI_API_KEY is set"
echo ""

# Build image if needed
echo "📦 Building Docker image..."
docker build -t video-processor-lambda . || {
    echo "❌ Docker build failed"
    exit 1
}

echo ""
echo "🚀 Starting Lambda container..."
docker run -d -p 9000:8080 \
  --name video-processor-test \
  -e OPENAI_API_KEY=$OPENAI_API_KEY \
  video-processor-lambda

# Wait for container to start
sleep 3

echo ""
echo "🧪 Running test..."
echo "Testing with short video (19 seconds)..."
echo ""

# Run test
curl -s -XPOST "http://localhost:9000/2015-03-31/functions/function/invocations" \
  -d @test_events/test_short_video.json | jq '.'

# Cleanup
echo ""
echo "🧹 Cleaning up..."
docker stop video-processor-test > /dev/null 2>&1
docker rm video-processor-test > /dev/null 2>&1

echo ""
echo "✅ Test complete!"

