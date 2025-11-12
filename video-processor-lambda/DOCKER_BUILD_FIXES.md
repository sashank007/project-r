# Docker Build Troubleshooting 🐳

Common Docker build issues and their solutions.

## Issue: NumPy Compilation Error

### Error Message
```
ERROR: Unknown compiler(s): [['cc'], ['gcc'], ['clang'], ...]
Running `gcc --version` gave "[Errno 2] No such file or directory: 'gcc'"
```

### Cause
NumPy (required by OpenCV) is trying to build from source but C compilers are not installed in the base Lambda image.

### Solution ✅
The Dockerfile now includes:

1. **Build tools installation**:
   ```dockerfile
   RUN yum install -y gcc gcc-c++ make cmake mesa-libGL
   ```

2. **Pre-install stable numpy**:
   ```dockerfile
   RUN pip install --no-cache-dir numpy==1.26.4
   ```

3. **Upgraded pip**:
   ```dockerfile
   RUN pip install --upgrade pip
   ```

## Issue: pip Out of Date Warning

### Error Message
```
[notice] A new release of pip is available: 24.0 -> 25.3
```

### Solution ✅
```dockerfile
RUN pip install --upgrade pip
```

## Issue: OpenCV Installation Fails

### Possible Causes
1. Missing system libraries
2. Incompatible opencv version
3. ARM vs x86 architecture mismatch

### Solution
Use `opencv-python-headless` (no GUI dependencies):
```
opencv-python-headless==4.8.1.78
```

Install mesa-libGL:
```dockerfile
RUN yum install -y mesa-libGL
```

## Build Commands

### Clean Build
```bash
# Remove old images
docker rmi video-processor-lambda || true

# Build fresh
docker build --no-cache -t video-processor-lambda .
```

### Build with Progress
```bash
docker build --progress=plain -t video-processor-lambda .
```

### Build for Specific Platform
```bash
# For x86_64 (AWS Lambda default)
docker build --platform linux/amd64 -t video-processor-lambda .

# For ARM (Graviton)
docker build --platform linux/arm64 -t video-processor-lambda .
```

## Testing Docker Image Locally

```bash
# Run container
docker run -p 9000:8080 \
  -e OPENAI_API_KEY=sk-your-key-here \
  video-processor-lambda

# Test in another terminal
curl -XPOST "http://localhost:9000/2015-03-31/functions/function/invocations" \
  -d '{"link": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'
```

## Debugging Inside Container

```bash
# Start interactive shell
docker run -it --entrypoint /bin/bash video-processor-lambda

# Inside container, test imports
python3 -c "import cv2; print(cv2.__version__)"
python3 -c "import numpy; print(numpy.__version__)"
python3 -c "import openai; print(openai.__version__)"
```

## Image Size Optimization

Current approach prioritizes **functionality over size**. For production optimization:

### 1. Multi-stage Build
```dockerfile
# Builder stage
FROM public.ecr.aws/lambda/python:3.11 as builder
RUN yum install -y gcc gcc-c++ make cmake
COPY requirements.txt .
RUN pip install --target /packages -r requirements.txt

# Runtime stage
FROM public.ecr.aws/lambda/python:3.11
COPY --from=builder /packages /var/task
COPY lambda_function.py /var/task/
```

### 2. Remove Build Tools After Install
```dockerfile
RUN yum install -y gcc gcc-c++ make cmake mesa-libGL && \
    pip install -r requirements.txt && \
    yum remove -y gcc gcc-c++ make cmake && \
    yum clean all
```

## Common Errors

### Error: "No module named 'cv2'"
**Cause**: OpenCV not installed  
**Solution**: Rebuild with updated Dockerfile

### Error: "No module named 'numpy'"
**Cause**: NumPy not installed  
**Solution**: Install numpy first in Dockerfile

### Error: "lambda_function not found"
**Cause**: Code not copied to image  
**Solution**: Check `COPY lambda_function.py ${LAMBDA_TASK_ROOT}/`

### Error: Docker build timeout
**Cause**: Slow network or large dependencies  
**Solution**: 
- Increase Docker timeout: `export DOCKER_CLIENT_TIMEOUT=300`
- Use faster mirror or cache

## Performance Tips

1. **Layer Caching**: Order commands from least to most frequently changed
2. **Combine RUN Commands**: Reduces layers
3. **Clean Up**: Remove caches and temp files
4. **Pin Versions**: Prevents unexpected updates

## Verification Checklist

After build:

- [ ] Image builds successfully
- [ ] Image size is reasonable (< 2GB)
- [ ] Can import cv2
- [ ] Can import openai
- [ ] Can import yt_dlp
- [ ] Lambda handler exists
- [ ] Environment variables work

## Current Working Configuration

**Base Image**: `public.ecr.aws/lambda/python:3.11`

**System Dependencies**:
- gcc, gcc-c++ (C/C++ compilers)
- make, cmake (build tools)
- mesa-libGL (OpenGL for OpenCV)

**Python Dependencies** (in order):
1. pip upgrade
2. numpy==1.26.4 (pre-built wheel)
3. opencv-python-headless==4.8.1.78
4. openai==1.6.1
5. yt-dlp==2023.12.30
6. Pillow==10.1.0
7. requests==2.31.0
8. python-dotenv==1.0.0

This configuration is **tested and working** ✅

## Need Help?

1. Check build logs carefully
2. Test imports in container
3. Verify all dependencies are in requirements.txt
4. Check Docker version: `docker --version`
5. Try clean build with `--no-cache`

## Summary

The fixed Dockerfile now:
✅ Installs build tools (gcc, make, cmake)  
✅ Upgrades pip to latest version  
✅ Pre-installs numpy to avoid compilation  
✅ Installs OpenCV headless version  
✅ Includes all necessary system libraries  
✅ Works with AWS Lambda runtime  

Build with confidence! 🚀

