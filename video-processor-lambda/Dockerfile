# Use AWS Lambda Python 3.11 base image
FROM public.ecr.aws/lambda/python:3.11

# Install system dependencies for OpenCV, FFmpeg, and build tools
RUN yum update -y && \
    yum install -y \
    gcc \
    gcc-c++ \
    make \
    cmake \
    mesa-libGL \
    && yum clean all

# Install FFmpeg (required for audio extraction from videos)
# Use static binary build for Lambda compatibility (works on x86_64)
RUN yum install -y wget tar xz && \
    cd /tmp && \
    wget -q https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz && \
    tar -xf ffmpeg-release-amd64-static.tar.xz && \
    mv ffmpeg-*-amd64-static/ffmpeg /usr/local/bin/ && \
    mv ffmpeg-*-amd64-static/ffprobe /usr/local/bin/ && \
    chmod +x /usr/local/bin/ffmpeg /usr/local/bin/ffprobe && \
    rm -rf ffmpeg-* && \
    yum remove -y wget tar xz && \
    yum clean all && \
    ffmpeg -version

# Upgrade pip to latest version
RUN pip install --upgrade pip

# Copy requirements and install Python dependencies
# This includes OpenCV, yt-dlp, and OpenAI SDK
COPY requirements.txt ${LAMBDA_TASK_ROOT}/

# Install numpy first (pre-built wheel) to avoid compilation issues
RUN pip install --no-cache-dir numpy==1.26.4

# Install remaining dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy function code
COPY lambda_function.py ${LAMBDA_TASK_ROOT}/

# Set the CMD to your handler
CMD [ "lambda_function.lambda_handler" ]

