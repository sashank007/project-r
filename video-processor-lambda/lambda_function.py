"""
Video Processing Lambda Function
Processes video links to extract audio transcription, visual content, and generate AI summaries with key points.
"""

import os
import io
import json
import logging
import tempfile
import re
import time
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

import cv2
import yt_dlp
import openai
import boto3
import base64
from urllib.parse import urlparse, unquote_plus
from datetime import datetime
import uuid
import threading
import hashlib
from PIL import Image
from pytubefix import YouTube
from youtube_transcript_api import YouTubeTranscriptApi
from googleapiclient.discovery import build

# ---------- Configuration ----------
# Get API keys from Lambda environment variables
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")  # Optional
ASSEMBLYAI_API_KEY = os.environ.get("ASSEMBLYAI_API_KEY")  # Optional - for audio transcription

# Transcription service selection: "aws_transcribe", "assemblyai", or "whisper" (default: aws_transcribe)
TRANSCRIPTION_SERVICE = os.environ.get("TRANSCRIPTION_SERVICE", "aws_transcribe")

# ---------- Logging ----------
logger = logging.getLogger()
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)
logger.setLevel(logging.INFO)

if not OPENAI_API_KEY:
    logger.error("OPENAI_API_KEY environment variable is not set!")
    # Don't raise here - let it fail gracefully in the handler

MAX_VIDEO_DURATION = int(os.environ.get("MAX_VIDEO_DURATION", "600"))  # 10 minutes default
FRAME_EXTRACT_INTERVAL = int(os.environ.get("FRAME_EXTRACT_INTERVAL", "5"))  # Extract 1 frame per 5 seconds (more comprehensive)
MAX_FRAMES_TO_ANALYZE = int(os.environ.get("MAX_FRAMES_TO_ANALYZE", "100"))  # Increased to analyze more frames
FRAMES_PER_BATCH = int(os.environ.get("FRAMES_PER_BATCH", "15"))  # Process 15 frames per API call
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "project-r-video-uploads")
S3_REGION = os.environ.get("S3_REGION", "us-east-1")
DYNAMODB_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME", "video-processing-jobs")

# ---------- Helper Functions ----------

def get_openai_client():
    """
    Create OpenAI client with proper configuration
    Handles proxy-related issues that might cause initialization errors
    """
    import os
    
    # Remove proxy env vars that might interfere with OpenAI client initialization
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'NO_PROXY', 'no_proxy', 'ALL_PROXY', 'all_proxy']
    original_proxies = {}
    for var in proxy_vars:
        if var in os.environ:
            original_proxies[var] = os.environ.pop(var)
    
    try:
        # Try creating client - some OpenAI versions don't accept proxies parameter
        # If env vars are removed, the library shouldn't try to use them
        try:
            client = openai.OpenAI(api_key=OPENAI_API_KEY)
            logger.debug("OpenAI client created successfully")
            return client
        except TypeError as e:
            # If TypeError occurs, it might be due to unexpected kwargs
            # Log and try alternative approach
            logger.warning(json.dumps({
                "event": "openai_client_init_warning",
                "error": str(e),
                "attempting_fallback": True
            }))
            # Try with explicit None for proxies if supported
            try:
                # Some versions might need explicit proxies=None
                import inspect
                sig = inspect.signature(openai.OpenAI.__init__)
                if 'proxies' in sig.parameters:
                    client = openai.OpenAI(api_key=OPENAI_API_KEY, proxies=None)
                else:
                    # proxies not supported, use basic init
                    client = openai.OpenAI(api_key=OPENAI_API_KEY)
                return client
            except Exception as e2:
                logger.error(json.dumps({
                    "event": "openai_client_init_failed",
                    "original_error": str(e),
                    "fallback_error": str(e2)
                }))
                raise e  # Raise original error
    finally:
        # Always restore proxy env vars
        for var, value in original_proxies.items():
            if var not in os.environ:
                os.environ[var] = value


def _err(status: int, msg: str, extra: Dict[str, Any] = None):
    """Standard error response"""
    body = {"error": msg}
    if extra:
        body.update(extra)
    
    # Log error response
    logger.error(json.dumps({
        "event": "error_response",
        "status_code": status,
        "error_message": msg,
        "extra": extra
    }))
    
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body)
    }


def extract_youtube_id(url: str) -> Optional[str]:
    """Extract YouTube video ID from URL"""
    patterns = [
        r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([^&\n?#]+)',
        r'youtube\.com\/embed\/([^&\n?#]+)',
        r'youtube\.com\/v\/([^&\n?#]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def detect_platform(url: str) -> str:
    """Detect video platform from URL"""
    url_lower = url.lower()
    if url.startswith('s3://') or '.s3.' in url_lower or 'amazonaws.com' in url_lower:
        return 'S3'
    elif 'youtube.com' in url_lower or 'youtu.be' in url_lower:
        return 'YouTube'
    elif 'instagram.com' in url_lower:
        return 'Instagram'
    elif 'tiktok.com' in url_lower:
        return 'TikTok'
    elif 'twitter.com' in url_lower or 'x.com' in url_lower:
        return 'Twitter'
    elif 'vimeo.com' in url_lower:
        return 'Vimeo'
    return 'Unknown'


def is_s3_url(url: str) -> bool:
    """Check if URL is an S3 URL"""
    return url.startswith('s3://') or '.s3.' in url.lower() or 'amazonaws.com' in url.lower()


def download_from_s3(s3_url: str, output_dir: str) -> Dict[str, Any]:
    """
    Download video from S3 bucket
    Supports both s3://bucket/key and https://bucket.s3.region.amazonaws.com/key formats
    Returns: dict with video_path, metadata
    """
    logger.info(f"Downloading video from S3: {s3_url}")
    
    try:
        s3_client = boto3.client('s3', region_name=S3_REGION)
        
        # Parse S3 URL
        if s3_url.startswith('s3://'):
            # s3://bucket/key format
            s3_path = s3_url[5:]  # Remove 's3://'
            bucket_name, key = s3_path.split('/', 1)
        else:
            # https://bucket.s3.region.amazonaws.com/key format
            parsed = urlparse(s3_url)
            bucket_name = parsed.netloc.split('.')[0]
            key = parsed.path.lstrip('/')
        
        logger.info(json.dumps({
            "event": "s3_download_start",
            "bucket": bucket_name,
            "key": key,
            "region": S3_REGION
        }))
        
        # Generate local filename
        filename = os.path.basename(key) or 'video.mp4'
        local_path = os.path.join(output_dir, filename)
        
        # Check if object exists and get metadata first (for better error messages)
        try:
            logger.info(f"Checking object existence: s3://{bucket_name}/{key}")
            s3_client.head_object(Bucket=bucket_name, Key=key)
            logger.info("Object exists, proceeding with download")
        except s3_client.exceptions.ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            error_message = e.response.get('Error', {}).get('Message', str(e))
            
            if error_code == '403':
                logger.error(json.dumps({
                    "event": "s3_permission_denied",
                    "bucket": bucket_name,
                    "key": key,
                    "error_code": error_code,
                    "error_message": error_message,
                    "hint": "Lambda execution role needs s3:GetObject permission for this bucket"
                }))
                raise PermissionError(f"S3 Access Denied (403): Lambda role needs s3:GetObject permission for bucket '{bucket_name}'. Error: {error_message}")
            elif error_code == '404':
                logger.error(json.dumps({
                    "event": "s3_object_not_found",
                    "bucket": bucket_name,
                    "key": key,
                    "error_code": error_code
                }))
                raise FileNotFoundError(f"S3 object not found: s3://{bucket_name}/{key}")
            else:
                logger.error(json.dumps({
                    "event": "s3_head_object_error",
                    "bucket": bucket_name,
                    "key": key,
                    "error_code": error_code,
                    "error_message": error_message
                }))
                raise
        
        # Download file
        logger.info(f"Downloading s3://{bucket_name}/{key} to {local_path}")
        s3_client.download_file(bucket_name, key, local_path)
        
        if not os.path.exists(local_path):
            raise FileNotFoundError(f"Download completed but file not found at {local_path}")
        
        logger.info(f"Download successful: {local_path}")
        
        # Get video metadata using OpenCV
        video = cv2.VideoCapture(local_path)
        fps = video.get(cv2.CAP_PROP_FPS)
        frame_count = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = int(frame_count / fps) if fps > 0 else 0
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        video.release()
        
        if duration > MAX_VIDEO_DURATION:
            raise ValueError(f"Video too long: {duration}s (max: {MAX_VIDEO_DURATION}s)")
        
        metadata = {
            'title': filename.rsplit('.', 1)[0] if '.' in filename else filename,
            'duration': duration,
            'description': '',
            'uploader': 'User Upload',
            'width': width,
            'height': height,
        }
        
        logger.info(json.dumps({
            "event": "s3_download_complete",
            "filename": filename,
            "duration": duration,
            "dimensions": f"{width}x{height}"
        }))
        
        return {
            'video_path': local_path,
            'audio_path': None,  # Will extract audio separately if needed
            'metadata': metadata
        }
    except PermissionError as e:
        logger.error(json.dumps({
            "event": "s3_permission_error",
            "error": str(e),
            "s3_url": s3_url
        }))
        raise
    except FileNotFoundError as e:
        logger.error(json.dumps({
            "event": "s3_file_not_found",
            "error": str(e),
            "s3_url": s3_url
        }))
        raise
    except Exception as e:
        logger.error(json.dumps({
            "event": "s3_download_failed",
            "error": str(e),
            "error_type": type(e).__name__,
            "s3_url": s3_url
        }))
        import traceback
        logger.error(f"S3 download traceback: {traceback.format_exc()}")
        raise


def get_youtube_transcript(video_id: str) -> Optional[str]:
    """
    Get YouTube transcript using Transcript API (no download, no bot check!)
    Returns: transcript text or None if not available
    """
    try:
        logger.info(f"Fetching YouTube transcript for: {video_id}")
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
        transcript = ' '.join([item['text'] for item in transcript_list])
        logger.info(f"Transcript retrieved: {len(transcript)} characters")
        return transcript
    except Exception as e:
        logger.warning(f"Transcript not available: {e}")
        return None


def get_youtube_metadata(video_id: str) -> Optional[Dict[str, Any]]:
    """
    Get YouTube video metadata using YouTube Data API v3
    Returns: metadata dict or None if API key not available
    """
    if not YOUTUBE_API_KEY:
        logger.info("YouTube API key not set, skipping metadata fetch")
        return None
    
    try:
        logger.info(f"Fetching YouTube metadata for: {video_id}")
        youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
        
        request = youtube.videos().list(
            part='snippet,contentDetails,statistics',
            id=video_id
        )
        response = request.execute()
        
        if not response.get('items'):
            logger.warning("Video not found in YouTube API")
            return None
        
        video = response['items'][0]
        snippet = video['snippet']
        content_details = video['contentDetails']
        
        metadata = {
            'title': snippet.get('title', 'Unknown'),
            'description': snippet.get('description', ''),
            'duration': content_details.get('duration', ''),
            'channel': snippet.get('channelTitle', 'Unknown'),
            'thumbnail': snippet.get('thumbnails', {}).get('high', {}).get('url', ''),
        }
        
        logger.info(f"Metadata retrieved: {metadata['title']}")
        return metadata
    except Exception as e:
        logger.error(f"YouTube API error: {e}")
        return None


def download_youtube_video(url: str, output_dir: str) -> Dict[str, Any]:
    """
    Download YouTube video using pytubefix (maintained fork that handles YouTube blocking)
    Returns: dict with video_path, metadata
    """
    logger.info(f"Downloading YouTube video with pytubefix: {url}")
    
    try:
        yt = YouTube(url)
        
        # Get highest resolution mp4 stream
        stream = yt.streams.filter(
            progressive=True,
            file_extension='mp4'
        ).order_by('resolution').desc().first()
        
        if not stream:
            # Fallback to any video stream
            stream = yt.streams.filter(
                file_extension='mp4'
            ).first()
        
        # Download video
        video_path = stream.download(output_path=output_dir)
        
        logger.info(f"Downloaded: {yt.title} ({yt.length}s)")
        
        return {
            'video_path': video_path,
            'audio_path': None,  # pytube progressive streams include audio
            'metadata': {
                'title': yt.title,
                'duration': yt.length,
                'description': yt.description or '',
                'uploader': yt.author or 'Unknown',
            }
        }
    except Exception as e:
        logger.error(f"Pytubefix download failed: {e}")
        raise


def download_video(url: str, output_dir: str, video_only: bool = False) -> Dict[str, Any]:
    """
    Download video using yt-dlp with anti-bot measures
    
    Args:
        url: Video URL
        output_dir: Directory to save video
        video_only: If True, download video without audio (lighter, less bot detection)
    
    Returns: dict with video_path, audio_path, metadata
    """
    logger.info(f"Downloading video from: {url} (video_only={video_only})")
    
    # For YouTube, prefer video-only to avoid bot detection on audio streams
    if video_only:
        format_string = 'bestvideo[ext=mp4]/best[ext=mp4]/best'
    else:
        format_string = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
    
    ydl_opts = {
        'format': format_string,
        'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
        'quiet': True,
        'no_warnings': True,
        # Anti-bot measures
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'referer': 'https://www.youtube.com/',
        'socket_timeout': 30,
        'retries': 3,
        'fragment_retries': 3,
        'skip_unavailable_fragments': True,
        # Slower extraction to avoid rate limits
        'sleep_interval': 1,
        'max_sleep_interval': 3,
    }
    
    # Only add audio extraction if not video_only
    if not video_only:
        ydl_opts['extract_audio'] = True
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            
            # Get file paths
            video_id = info.get('id', 'video')
            video_path = os.path.join(output_dir, f"{video_id}.mp4")
            audio_path = os.path.join(output_dir, f"{video_id}.mp3")
            
            # Check duration
            duration = info.get('duration', 0)
            if duration > MAX_VIDEO_DURATION:
                raise ValueError(f"Video too long: {duration}s (max: {MAX_VIDEO_DURATION}s)")
            
            metadata = {
                'title': info.get('title', 'Unknown'),
                'duration': duration,
                'description': info.get('description', ''),
                'uploader': info.get('uploader', 'Unknown'),
            }
            
            logger.info(f"Downloaded: {metadata['title']} ({duration}s)")
            
            return {
                'video_path': video_path if os.path.exists(video_path) else None,
                'audio_path': audio_path if os.path.exists(audio_path) else None,
                'metadata': metadata
            }
    except Exception as e:
        logger.error(f"Download failed: {str(e)}")
        raise


def detect_video_orientation(video_path: str) -> str:
    """
    Detect video orientation (vertical vs horizontal) using OpenCV
    Returns: 'vertical' or 'horizontal'
    """
    try:
        video = cv2.VideoCapture(video_path)
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        video.release()
        
        orientation = 'vertical' if height > width else 'horizontal'
        logger.info(f"Video orientation detected: {orientation} ({width}x{height})")
        return orientation
    except Exception as e:
        logger.error(f"Orientation detection failed: {str(e)}")
        return 'horizontal'  # Default fallback


def detect_screen_recording(video_path: str, frames: List[str]) -> bool:
    """
    Detect if video is a screen recording using heuristics and GPT-4 Vision
    Returns: True if likely a screen recording, False otherwise
    """
    try:
        # Heuristic 1: Check aspect ratio (vertical videos more likely to be screen recordings)
        video = cv2.VideoCapture(video_path)
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        video.release()
        
        aspect_ratio = height / width if width > 0 else 1.0
        is_vertical = height > width
        
        # Heuristic 2: Use GPT-4 Vision to analyze frames for screen-like content
        if not frames:
            return False
        
        # Sample a few frames for analysis
        sample_frames = frames[:min(3, len(frames))]
        
        try:
            client = get_openai_client()
            
            # Prepare base64 encoded frames
            base64_frames = []
            for frame_path in sample_frames:
                with open(frame_path, 'rb') as img_file:
                    base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
            
            content = [{
                "type": "text",
                "text": "Analyze these video frames. Determine if this appears to be a screen recording (showing a phone/computer screen with UI elements, apps, menus, buttons, text interfaces). Respond with only 'yes' or 'no'."
            }]
            
            for frame in base64_frames:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{frame}"
                    }
                })
            
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that analyzes video frames to determine if they show screen recordings."},
                    {"role": "user", "content": content}
                ],
                max_completion_tokens=10,
                temperature=0.7
            )
            
            vision_result = response.choices[0].message.content.lower()
            is_screen_recording = 'yes' in vision_result or 'screen' in vision_result
            
            # Combine heuristics: vertical + vision detection = likely screen recording
            if is_vertical and is_screen_recording:
                logger.info("Screen recording detected: vertical orientation + vision confirmation")
                return True
            elif is_screen_recording:
                logger.info("Screen recording detected: vision confirmation")
                return True
            elif is_vertical and aspect_ratio > 1.5:
                logger.info("Screen recording likely: vertical with high aspect ratio")
                return True
            
            return False
        except Exception as e:
            logger.warning(f"Vision-based screen detection failed: {e}, using aspect ratio only")
            # Fallback to aspect ratio only
            return is_vertical and aspect_ratio > 1.5
            
    except Exception as e:
        logger.error(f"Screen recording detection failed: {str(e)}")
        return False


def extract_frames(video_path: str, output_dir: str, interval: int = 30, is_vertical: bool = False, is_screen_recording: bool = False, max_frames: int = None) -> List[str]:
    """
    Extract frames from video using OpenCV with adaptive intervals
    Reference: https://cookbook.openai.com/examples/gpt_with_vision_for_video_understanding
    
    Args:
        video_path: Path to video file
        output_dir: Directory to save frames
        interval: Base interval in seconds (will be adjusted based on video type)
        is_vertical: Whether video is vertical orientation
        is_screen_recording: Whether video is a screen recording
        max_frames: Maximum frames to extract (defaults to MAX_FRAMES_TO_ANALYZE)
    
    Returns: list of frame file paths
    """
    if not video_path or not os.path.exists(video_path):
        logger.warning("No video file to extract frames from")
        return []
    
    # Adjust interval based on video type - extract more frames for comprehensive analysis
    if is_screen_recording:
        # Screen recordings: extract every 3-5 seconds for comprehensive coverage
        adjusted_interval = max(3, interval // 2)
        adjusted_max_frames = max_frames or MAX_FRAMES_TO_ANALYZE  # Use full limit
        logger.info(f"Screen recording detected: using interval {adjusted_interval}s, max {adjusted_max_frames} frames")
    elif is_vertical:
        # Vertical videos: extract every 5 seconds
        adjusted_interval = max(5, interval // 2)
        adjusted_max_frames = max_frames or MAX_FRAMES_TO_ANALYZE
        logger.info(f"Vertical video detected: using interval {adjusted_interval}s, max {adjusted_max_frames} frames")
    else:
        # Regular videos: extract every 5 seconds (reduced from 30)
        adjusted_interval = max(5, interval // 6)  # More frequent extraction
        adjusted_max_frames = max_frames or MAX_FRAMES_TO_ANALYZE
        logger.info(f"Regular video: using interval {adjusted_interval}s, max {adjusted_max_frames} frames")
    
    logger.info(f"Extracting frames using OpenCV (interval: {adjusted_interval}s)...")
    
    try:
        video = cv2.VideoCapture(video_path)
        
        # Get video properties
        fps = video.get(cv2.CAP_PROP_FPS)
        total_frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        
        logger.info(f"Video: {fps} fps, {total_frames} total frames")
        
        # Calculate frame interval based on desired time interval
        frame_interval = int(fps * adjusted_interval) if fps > 0 else 30  # Extract 1 frame every N seconds
        
        frame_paths = []
        frame_count = 0
        saved_count = 0
        
        while video.isOpened() and saved_count < adjusted_max_frames:
            success, frame = video.read()
            if not success:
                break
            
            # Only save frames at the specified interval
            if frame_count % frame_interval == 0:
                frame_path = os.path.join(output_dir, f'frame_{saved_count:04d}.jpg')
                cv2.imwrite(frame_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                frame_paths.append(frame_path)
                saved_count += 1
            
            frame_count += 1
        
        video.release()
        
        logger.info(f"Extracted {len(frame_paths)} frames from {frame_count} total")
        return frame_paths
        
    except Exception as e:
        logger.error(f"Frame extraction failed: {str(e)}")
        return []


def transcribe_audio_aws(audio_path: str) -> str:
    """
    Transcribe audio using AWS Transcribe
    Returns: transcription text (empty string if transcription fails)
    """
    if not audio_path or not os.path.exists(audio_path):
        logger.warning("No audio file to transcribe")
        return ""
    
    logger.info("Transcribing audio with AWS Transcribe...")
    
    try:
        transcribe_client = boto3.client('transcribe', region_name=S3_REGION)
        
        # Generate unique job name
        job_name = f"transcribe-{uuid.uuid4().hex[:16]}"
        
        # Upload audio to S3 temporarily
        audio_key = f"temp-audio/{job_name}.mp3"
        s3_client = boto3.client('s3', region_name=S3_REGION)
        
        logger.info(f"Uploading audio to S3: {audio_key}")
        with open(audio_path, 'rb') as audio_file:
            s3_client.upload_fileobj(
                audio_file,
                S3_BUCKET_NAME,
                audio_key,
                ExtraArgs={'ContentType': 'audio/mpeg'}
            )
        
        audio_uri = f"s3://{S3_BUCKET_NAME}/{audio_key}"
        
        # Start transcription job
        logger.info(f"Starting transcription job: {job_name}")
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={'MediaFileUri': audio_uri},
            MediaFormat='mp3',
            LanguageCode='en-US'  # Can be made configurable
        )
        
        # Poll for completion (with timeout)
        max_wait_time = 300  # 5 minutes max
        start_time = time.time()
        poll_interval = 2  # Check every 2 seconds
        
        while True:
            response = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
            status = response['TranscriptionJob']['TranscriptionJobStatus']
            
            if status == 'COMPLETED':
                # Get transcript from S3
                transcript_uri = response['TranscriptionJob']['Transcript']['TranscriptFileUri']
                import requests
                transcript_response = requests.get(transcript_uri)
                transcript_data = transcript_response.json()
                
                transcript_text = transcript_data['results']['transcripts'][0]['transcript']
                
                # Clean up S3 audio file
                try:
                    s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=audio_key)
                except:
                    pass
                
                # Delete transcription job
                try:
                    transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)
                except:
                    pass
                
                logger.info(f"Transcription complete: {len(transcript_text)} chars")
                return transcript_text
                
            elif status == 'FAILED':
                failure_reason = response['TranscriptionJob'].get('FailureReason', 'Unknown error')
                logger.error(json.dumps({
                    "event": "aws_transcribe_failed",
                    "job_name": job_name,
                    "failure_reason": failure_reason
                }))
                # Clean up
                try:
                    s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=audio_key)
                    transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)
                except:
                    pass
                return ""
            
            # Check timeout
            if time.time() - start_time > max_wait_time:
                logger.warning(f"Transcription timeout after {max_wait_time}s")
                # Clean up
                try:
                    s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=audio_key)
                    transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)
                except:
                    pass
                return ""
            
            time.sleep(poll_interval)
            
    except Exception as e:
        error_str = str(e)
        logger.error(json.dumps({
            "event": "aws_transcribe_error",
            "error": error_str,
            "error_type": type(e).__name__
        }))
        return ""


def transcribe_audio_assemblyai(audio_path: str) -> str:
    """
    Transcribe audio using AssemblyAI API
    Returns: transcription text (empty string if transcription fails)
    """
    if not audio_path or not os.path.exists(audio_path):
        logger.warning("No audio file to transcribe")
        return ""
    
    if not ASSEMBLYAI_API_KEY:
        logger.warning("ASSEMBLYAI_API_KEY not set, skipping transcription")
        return ""
    
    logger.info("Transcribing audio with AssemblyAI...")
    
    try:
        import requests
        
        # Step 1: Upload audio file
        upload_url = "https://api.assemblyai.com/v2/upload"
        headers = {"authorization": ASSEMBLYAI_API_KEY}
        
        with open(audio_path, 'rb') as audio_file:
            upload_response = requests.post(
                upload_url,
                headers=headers,
                files={"file": audio_file}
            )
        
        if upload_response.status_code != 200:
            logger.error(f"AssemblyAI upload failed: {upload_response.text}")
            return ""
        
        audio_url = upload_response.json()['upload_url']
        
        # Step 2: Submit transcription request
        transcript_url = "https://api.assemblyai.com/v2/transcript"
        transcript_response = requests.post(
            transcript_url,
            headers=headers,
            json={"audio_url": audio_url}
        )
        
        if transcript_response.status_code != 200:
            logger.error(f"AssemblyAI transcription request failed: {transcript_response.text}")
            return ""
        
        transcript_id = transcript_response.json()['id']
        
        # Step 3: Poll for completion
        polling_url = f"{transcript_url}/{transcript_id}"
        max_wait_time = 300  # 5 minutes
        start_time = time.time()
        poll_interval = 3  # Check every 3 seconds
        
        while True:
            polling_response = requests.get(polling_url, headers=headers)
            status = polling_response.json()['status']
            
            if status == 'completed':
                transcript_text = polling_response.json()['text']
                logger.info(f"Transcription complete: {len(transcript_text)} chars")
                return transcript_text
            elif status == 'error':
                error_msg = polling_response.json().get('error', 'Unknown error')
                logger.error(f"AssemblyAI transcription failed: {error_msg}")
                return ""
            
            # Check timeout
            if time.time() - start_time > max_wait_time:
                logger.warning(f"Transcription timeout after {max_wait_time}s")
                return ""
            
            time.sleep(poll_interval)
            
    except Exception as e:
        error_str = str(e)
        logger.error(json.dumps({
            "event": "assemblyai_transcribe_error",
            "error": error_str,
            "error_type": type(e).__name__
        }))
        return ""


def transcribe_audio_whisper(audio_path: str) -> str:
    """
    Transcribe audio using OpenAI Whisper API (legacy)
    Returns: transcription text (empty string if transcription fails)
    """
    if not audio_path or not os.path.exists(audio_path):
        logger.warning("No audio file to transcribe")
        return ""
    
    logger.info("Transcribing audio with OpenAI Whisper...")
    
    try:
        client = get_openai_client()
        
        with open(audio_path, 'rb') as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",  # Use whisper-1 instead of gpt-4o-transcribe
                file=audio_file
            )
        
        transcript_text = transcript.text if hasattr(transcript, 'text') else str(transcript)
        logger.info(f"Transcription complete: {len(transcript_text)} chars")
        return transcript_text
    except Exception as e:
        error_str = str(e)
        if "does not have access to model" in error_str or "model_not_found" in error_str:
            logger.warning(json.dumps({
                "event": "whisper_access_denied",
                "error": error_str,
                "hint": "Whisper API access not enabled. Try AWS Transcribe or AssemblyAI instead."
            }))
        else:
            logger.error(json.dumps({
                "event": "whisper_transcribe_error",
                "error": error_str,
                "error_type": type(e).__name__
            }))
        return ""


def transcribe_audio(audio_path: str) -> str:
    """
    Transcribe audio using the configured transcription service
    Returns: transcription text (empty string if transcription fails)
    """
    if not audio_path or not os.path.exists(audio_path):
        logger.warning("No audio file to transcribe")
        return ""
    
    service = TRANSCRIPTION_SERVICE.lower()
    
    if service == "aws_transcribe":
        return transcribe_audio_aws(audio_path)
    elif service == "assemblyai":
        return transcribe_audio_assemblyai(audio_path)
    elif service == "whisper":
        return transcribe_audio_whisper(audio_path)
    else:
        logger.warning(f"Unknown transcription service: {service}, falling back to AWS Transcribe")
        return transcribe_audio_aws(audio_path)


def extract_text_from_frames(frame_paths: List[str]) -> str:
    """
    Extract text from frames using GPT-4 Vision OCR
    Optimized for screen recordings
    Returns: concatenated text content from all frames
    """
    if not frame_paths:
        logger.warning("No frames to extract text from")
        return ""
    
    logger.info(f"Extracting text from {len(frame_paths)} frames using GPT-4 Vision OCR...")
    
    try:
        client = get_openai_client()
        
        all_extracted_text = []
        
        # Process frames in batches to avoid token limits
        batch_size = 5
        for i in range(0, len(frame_paths), batch_size):
            batch_frames = frame_paths[i:i+batch_size]
            
            # Prepare base64 encoded frames
            base64_frames = []
            for frame_path in batch_frames:
                with open(frame_path, 'rb') as img_file:
                    base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
            
            content = [{
                "type": "text",
                "text": "Extract ALL visible text from these screen recording frames. Include button labels, menu items, app names, UI elements, and any other text visible on screen. Be thorough and accurate. Return only the extracted text, one item per line if multiple items."
            }]
            
            for frame in base64_frames:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{frame}"
                    }
                })
            
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that extracts text from screen recording frames using OCR."},
                    {"role": "user", "content": content}
                ],
                max_completion_tokens=500,
                temperature=0.7
            )
            
            extracted_text = response.choices[0].message.content
            if extracted_text:
                all_extracted_text.append(extracted_text)
        
        combined_text = "\n".join(all_extracted_text)
        logger.info(f"OCR extraction complete: {len(combined_text)} characters extracted")
        return combined_text
        
    except Exception as e:
        logger.error(f"OCR extraction failed: {str(e)}")
        return ""


def select_key_frames(frame_paths: List[str], num_frames: int = 3) -> List[str]:
    """
    Use AI to select the most important/representative frames from a video
    Returns: List of frame file paths for the selected key frames
    """
    if not frame_paths or len(frame_paths) <= num_frames:
        # If we have fewer frames than requested, return all
        return frame_paths[:num_frames]
    
    logger.info(f"Selecting {num_frames} key frames from {len(frame_paths)} total frames...")
    
    try:
        import base64
        client = get_openai_client()
        
        # Prepare all frames with indices
        base64_frames = []
        for idx, frame_path in enumerate(frame_paths):
            with open(frame_path, 'rb') as img_file:
                base64_frames.append({
                    'index': idx,
                    'data': base64.b64encode(img_file.read()).decode('utf-8'),
                    'path': frame_path
                })
        
        # If we have too many frames, sample them first to reduce API costs
        if len(base64_frames) > 20:
            # Sample frames evenly across the video
            sample_rate = len(base64_frames) // 20
            sampled_frames = base64_frames[0::sample_rate]
            logger.info(f"Sampled {len(sampled_frames)} frames for key frame selection")
        else:
            sampled_frames = base64_frames
        
        # Build prompt to select key frames
        content = [{
            "type": "text",
            "text": f"""Analyze these {len(sampled_frames)} video frames and select the {num_frames} MOST IMPORTANT and REPRESENTATIVE frames.

Consider:
- Frames that show key moments, important information, or significant visual content
- Frames that best represent the main topics or themes
- Frames with clear, informative visuals (not blurry or transitional)
- Frames that together tell the story of the video

Return ONLY a JSON array of frame indices (0-based) for the selected frames, ordered by importance:
{{"selected_indices": [0, 5, 12]}}

Select exactly {num_frames} frames."""
        }]
        
        # Add all sampled frames
        for frame in sampled_frames:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{frame['data']}"
                }
            })
        
        # Call GPT-4 Vision to select frames
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that analyzes video frames to select the most important and representative ones. Always respond with valid JSON."},
                {"role": "user", "content": content}
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=100,
            temperature=0.3  # Lower temperature for more consistent selection
        )
        
        result = json.loads(response.choices[0].message.content)
        selected_indices = result.get("selected_indices", [])
        
        if not selected_indices or len(selected_indices) == 0:
            logger.warning("No frames selected by AI, using evenly spaced frames")
            # Use evenly spaced frames as fallback
            step = max(1, len(sampled_frames) // num_frames)
            selected_indices = [i * step for i in range(num_frames) if i * step < len(sampled_frames)]
        
        # Ensure we have exactly num_frames (or as many as available)
        selected_indices = selected_indices[:num_frames]
        
        # If we don't have enough, fill with evenly spaced frames
        if len(selected_indices) < num_frames:
            available_indices = set(selected_indices)
            step = max(1, len(sampled_frames) // num_frames)
            for i in range(num_frames):
                idx = i * step
                if idx < len(sampled_frames) and idx not in available_indices:
                    selected_indices.append(idx)
                    available_indices.add(idx)
                if len(selected_indices) >= num_frames:
                    break
        
        # Map sampled frame indices back to original frame paths
        selected_frames = []
        for idx in selected_indices[:num_frames]:
            if 0 <= idx < len(sampled_frames):
                selected_frames.append(sampled_frames[idx]['path'])
        
        # Ensure we return exactly num_frames (or as many as available)
        if len(selected_frames) < num_frames and len(sampled_frames) > len(selected_frames):
            # Fill remaining slots with evenly spaced frames
            used_paths = set(selected_frames)
            step = max(1, len(sampled_frames) // num_frames)
            for i in range(len(selected_frames), num_frames):
                idx = (i * step) % len(sampled_frames)
                if sampled_frames[idx]['path'] not in used_paths:
                    selected_frames.append(sampled_frames[idx]['path'])
                    used_paths.add(sampled_frames[idx]['path'])
        
        logger.info(f"Selected {len(selected_frames)} key frames (requested {num_frames})")
        return selected_frames[:num_frames]  # Ensure we don't return more than requested
        
    except Exception as e:
        logger.error(f"Key frame selection failed: {str(e)}")
        # Fallback: return evenly spaced frames
        import math
        step = max(1, len(frame_paths) // num_frames)
        fallback_frames = [frame_paths[i * step] for i in range(num_frames) if i * step < len(frame_paths)]
        logger.info(f"Using fallback: {len(fallback_frames)} evenly spaced frames")
        return fallback_frames


def upload_transcript_to_s3(transcript: str, job_id: str) -> Optional[str]:
    """
    Upload transcript text to S3 and return URL
    Returns: S3 URL for the transcript, or None if upload fails
    """
    if not transcript:
        logger.warning("No transcript to upload")
        return None
    
    try:
        s3_client = boto3.client('s3', region_name=S3_REGION)
        
        # Generate S3 key for transcript
        s3_key = f"transcripts/{job_id}/transcript.txt"
        
        logger.info(f"Uploading transcript to S3: {s3_key} ({len(transcript)} chars)")
        
        # Upload transcript as text file
        transcript_bytes = transcript.encode('utf-8')
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Body=transcript_bytes,
            ContentType='text/plain; charset=utf-8'
        )
        
        # Generate direct S3 URL
        s3_url = f"https://{S3_BUCKET_NAME}.s3.{S3_REGION}.amazonaws.com/{s3_key}"
        
        logger.info(f"✓ Uploaded transcript to S3: {s3_key} -> {s3_url}")
        return s3_url
        
    except Exception as e:
        logger.error(json.dumps({
            "event": "transcript_upload_failed",
            "job_id": job_id,
            "error": str(e),
            "error_type": type(e).__name__
        }))
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return None


def upload_thumbnails_to_s3(frame_paths: List[str], job_id: str) -> List[str]:
    """
    Upload thumbnail frames to S3 and return URLs
    Returns: List of S3 URLs for the thumbnails
    """
    if not frame_paths:
        logger.warning("No frame paths provided for thumbnail upload")
        return []
    
    s3_urls = []
    s3_client = boto3.client('s3', region_name=S3_REGION)
    
    logger.info(f"Uploading {len(frame_paths)} thumbnails to S3 for job {job_id}")
    
    for idx, frame_path in enumerate(frame_paths):
        try:
            # Verify frame file exists
            if not os.path.exists(frame_path):
                logger.error(f"Frame file does not exist: {frame_path}")
                continue
            
            # Check file size
            file_size = os.path.getsize(frame_path)
            if file_size == 0:
                logger.error(f"Frame file is empty: {frame_path}")
                continue
            
            logger.info(f"Uploading thumbnail {idx+1}/{len(frame_paths)}: {frame_path} ({file_size} bytes)")
            
            # Generate S3 key for thumbnail
            s3_key = f"thumbnails/{job_id}/frame_{idx}.jpg"
            
            # Upload to S3
            with open(frame_path, 'rb') as img_file:
                s3_client.upload_fileobj(
                    img_file,
                    S3_BUCKET_NAME,
                    s3_key,
                    ExtraArgs={'ContentType': 'image/jpeg'}
                )
            
            # Generate direct S3 URL (requires public read access for thumbnails folder)
            s3_url = f"https://{S3_BUCKET_NAME}.s3.{S3_REGION}.amazonaws.com/{s3_key}"
            s3_urls.append(s3_url)
            
            logger.info(f"✓ Uploaded thumbnail {idx+1}/{len(frame_paths)} to S3: {s3_key} -> {s3_url}")
        except Exception as e:
            logger.error(json.dumps({
                "event": "thumbnail_upload_failed",
                "frame_index": idx,
                "frame_path": frame_path,
                "job_id": job_id,
                "error": str(e),
                "error_type": type(e).__name__
            }))
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
    
    logger.info(f"Successfully uploaded {len(s3_urls)}/{len(frame_paths)} thumbnails to S3")
    return s3_urls


def frames_to_base64(frame_paths: List[str]) -> List[str]:
    """
    Convert frame file paths to base64 encoded strings
    Returns: List of base64 encoded image strings
    NOTE: For DynamoDB storage, use upload_thumbnails_to_s3 instead to avoid size limits
    """
    base64_frames = []
    for frame_path in frame_paths:
        try:
            with open(frame_path, 'rb') as img_file:
                base64_data = base64.b64encode(img_file.read()).decode('utf-8')
                # Add data URI prefix for easy display
                base64_frames.append(f"data:image/jpeg;base64,{base64_data}")
        except Exception as e:
            logger.warning(f"Failed to encode frame {frame_path}: {e}")
    
    return base64_frames


def extract_text_and_analyze_frames(frame_paths: List[str]) -> Tuple[str, str]:
    """
    Combined OCR extraction and visual analysis for screen recordings
    Does both in a single API call to save time
    Returns: (extracted_text, visual_analysis)
    """
    if not frame_paths:
        logger.warning("No frames to analyze")
        return "", ""
    
    logger.info(f"Extracting text and analyzing {len(frame_paths)} frames with GPT-4 Vision (combined)...")
    
    try:
        import base64
        client = get_openai_client()
        
        # Prepare base64 encoded frames
        base64_frames = []
        for frame_path in frame_paths:
            with open(frame_path, 'rb') as img_file:
                base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
        
        # Process frames in batches to analyze the entire video comprehensively
        all_extracted_texts = []
        all_analyses = []
        batch_size = FRAMES_PER_BATCH
        
        for batch_start in range(0, len(base64_frames), batch_size):
            batch_end = min(batch_start + batch_size, len(base64_frames))
            batch_frames = base64_frames[batch_start:batch_end]
            batch_num = (batch_start // batch_size) + 1
            total_batches = (len(base64_frames) + batch_size - 1) // batch_size
            
            logger.info(f"Processing screen recording batch {batch_num}/{total_batches} ({len(batch_frames)} frames)")
            
            # Build combined prompt for this batch
            content = [{
                "type": "text",
                "text": f"""These are frames {batch_start+1}-{batch_end} from a screen recording video (batch {batch_num} of {total_batches}).

Provide COMPREHENSIVE analysis of these frames:

1. **EXTRACTED TEXT**: 
   - Extract ALL visible text from the screen
   - Include button labels, menu items, app names, UI elements
   - Capture any text, numbers, or symbols visible
   - List each text item clearly and completely
   - Note the context or location of each text element

2. **VISUAL ANALYSIS**: Provide DETAILED description including:
   - What application or software is being used?
   - What specific actions or interactions are shown?
   - What UI elements, menus, or controls are visible?
   - What workflow, process, or steps are being demonstrated?
   - What tools, features, or functions are being used?
   - What is the purpose or goal of this segment?
   - How does this segment progress the tutorial/workflow?
   - Any important details, settings, or configurations shown?

Be extremely thorough and detailed. Describe everything visible and analyze the meaning and purpose.

Format your response as JSON:
{{
  "extracted_text": "All text items from the screen in this segment, one per line with context",
  "visual_analysis": "Comprehensive and detailed description of all visual content, actions, and purpose in this segment"
}}"""
            }]
            
            # Add all frames in this batch
            for frame in batch_frames:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{frame}"
                    }
                })
            
            # Analyze this batch
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that extracts text from screen recordings and analyzes visual content. Always respond with valid JSON."},
                        {"role": "user", "content": content}
                    ],
                    response_format={"type": "json_object"},
                    max_completion_tokens=1000,
                    temperature=0.7
                )
                
                result = json.loads(response.choices[0].message.content)
                batch_text = result.get("extracted_text", "")
                batch_analysis = result.get("visual_analysis", "")
                
                if batch_text:
                    all_extracted_texts.append(batch_text)
                if batch_analysis:
                    all_analyses.append({
                        "batch": batch_num,
                        "frames": f"{batch_start+1}-{batch_end}",
                        "analysis": batch_analysis
                    })
                
                logger.info(f"Batch {batch_num} complete: {len(batch_text)} chars text, {len(batch_analysis)} chars analysis")
            except Exception as e:
                logger.error(f"Batch {batch_num} analysis failed: {str(e)}")
                continue
        
        # Combine all extracted text
        extracted_text = "\n".join(all_extracted_texts)
        
        # Synthesize all batch analyses into comprehensive visual analysis
        if all_analyses:
            combined_analyses = "\n\n".join([
                f"Segment {a['batch']} (frames {a['frames']}): {a['analysis']}"
                for a in all_analyses
            ])
            
            synthesis_prompt = f"""You have analyzed a screen recording video by processing it in {len(all_analyses)} segments. Here are the detailed analyses:

{combined_analyses}

Based on all these segment analyses, provide a COMPREHENSIVE and DETAILED description of the ENTIRE screen recording that:

1. **Complete Workflow & Tutorial**:
   - Full step-by-step workflow or tutorial being demonstrated
   - Complete sequence of actions from start to finish
   - All processes, procedures, or methods shown
   - Complete understanding of what is being taught

2. **All Steps & Processes**:
   - Every single step, action, or interaction shown
   - Complete sequence of operations performed
   - All procedures, techniques, or methods demonstrated
   - Full progression from beginning to end

3. **Complete Tool & App Inventory**:
   - All applications, software, or tools used
   - All features, functions, or capabilities demonstrated
   - All UI elements, menus, or controls interacted with
   - Complete list of technologies or platforms shown

4. **Detailed Visual Content**:
   - Complete description of all visual elements
   - All text, labels, and on-screen information
   - All UI components, layouts, and designs
   - Complete visual narrative of the tutorial

5. **Comprehensive Understanding**:
   - Complete understanding of what the video teaches
   - Full context and purpose of the tutorial
   - All important details and nuances
   - Complete picture of the educational value

Be EXTREMELY comprehensive, detailed, and thorough. Cover every aspect of the screen recording. This analysis will be used to generate summaries and help users understand the complete tutorial."""
            
            synthesis_response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that synthesizes multiple screen recording segment analyses into a comprehensive understanding of the entire tutorial/workflow."},
                    {"role": "user", "content": synthesis_prompt}
                ],
                max_completion_tokens=1500,
                temperature=0.7
            )
            
            visual_analysis = synthesis_response.choices[0].message.content
        else:
            visual_analysis = ""
        
        logger.info(f"Comprehensive screen recording analysis complete: {len(extracted_text)} chars text, {len(visual_analysis)} chars analysis (from {len(all_analyses)} batches)")
        return extracted_text, visual_analysis
        
    except Exception as e:
        logger.error(f"Combined OCR and visual analysis failed: {str(e)}")
        # Fallback to separate calls
        logger.info("Falling back to separate OCR and visual analysis...")
        extracted_text = extract_text_from_frames(frame_paths)
        visual_analysis = analyze_frames_with_vision(frame_paths)
        return extracted_text, visual_analysis


def analyze_frames_with_vision(frame_paths: List[str]) -> str:
    """
    Analyze ALL video frames in batches and accumulate results
    Processes frames comprehensively to understand the full video content
    Returns: accumulated description of visual content from all frames
    """
    if not frame_paths:
        logger.warning("No frames to analyze")
        return ""
    
    logger.info(f"Analyzing {len(frame_paths)} frames with GPT-4 Vision (batch processing)...")
    
    try:
        import base64
        client = get_openai_client()
        
        # Prepare base64 encoded frames
        base64_frames = []
        for frame_path in frame_paths:
            with open(frame_path, 'rb') as img_file:
                base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
        
        # Process frames in batches to analyze the entire video
        all_analyses = []
        batch_size = FRAMES_PER_BATCH
        
        for batch_start in range(0, len(base64_frames), batch_size):
            batch_end = min(batch_start + batch_size, len(base64_frames))
            batch_frames = base64_frames[batch_start:batch_end]
            batch_num = (batch_start // batch_size) + 1
            total_batches = (len(base64_frames) + batch_size - 1) // batch_size
            
            logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch_frames)} frames)")
            
            # Build the message content for this batch
            content = [
                {
                    "type": "text",
                    "text": f"""These are frames {batch_start+1}-{batch_end} from a video (batch {batch_num} of {total_batches}). 

Provide a DETAILED and COMPREHENSIVE analysis of the visual content in these frames. Describe:

1. **What's Happening**: 
   - What actions, activities, or events are occurring in this segment?
   - Who or what is the focus? (person, object, screen, etc.)
   - What is the context or setting?

2. **Visual Elements**:
   - What objects, tools, or items are visible?
   - Any text, labels, or UI elements shown?
   - Diagrams, charts, or visual aids present?
   - Colors, layout, or design elements?

3. **Content Analysis**:
   - What topics, concepts, or subjects are being covered?
   - What educational or informational content is presented?
   - What skills, techniques, or processes are demonstrated?
   - Any specific instructions, steps, or procedures shown?

4. **Details & Observations**:
   - Specific details about what's visible on screen
   - Any notable changes or progression from previous segments
   - Important visual cues or indicators
   - Context clues that help understand the content

5. **Purpose & Intent**:
   - What is the purpose of this segment?
   - What is the viewer meant to learn or understand?
   - How does this segment contribute to the overall video?

Be extremely detailed, specific, and comprehensive. Describe everything you see and analyze the meaning and context."""
                }
            ]
            
            # Add all frames in this batch
            for frame in batch_frames:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{frame}"
                    }
                })
            
            # Analyze this batch
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that analyzes video frames to describe visual content, text, diagrams, and key elements. Focus on what's unique or important in this segment."},
                        {"role": "user", "content": content}
                    ],
                    max_completion_tokens=800,
                    temperature=0.7
                )
                
                batch_analysis = response.choices[0].message.content
                all_analyses.append({
                    "batch": batch_num,
                    "frames": f"{batch_start+1}-{batch_end}",
                    "analysis": batch_analysis
                })
                logger.info(f"Batch {batch_num} analysis complete: {len(batch_analysis)} chars")
            except Exception as e:
                logger.error(f"Batch {batch_num} analysis failed: {str(e)}")
                # Continue with other batches even if one fails
                continue
        
        # Combine all batch analyses into comprehensive summary
        if not all_analyses:
            logger.warning("No batch analyses completed")
            return ""
        
        # Create a comprehensive summary from all batches
        combined_analyses = "\n\n".join([
            f"Segment {a['batch']} (frames {a['frames']}): {a['analysis']}"
            for a in all_analyses
        ])
        
        logger.info(f"Processed {len(all_analyses)} batches, combining into comprehensive analysis...")
        
        # Use GPT-4 to synthesize all batch analyses into one comprehensive description
        synthesis_prompt = f"""You have analyzed a video by processing it in {len(all_analyses)} segments. Here are the detailed analyses from each segment:

{combined_analyses}

Based on all these segment analyses, provide a COMPREHENSIVE and DETAILED description of the ENTIRE video that:

1. **Overall Narrative & Progression**:
   - What is the complete story, tutorial, or narrative arc?
   - How does the content progress from beginning to end?
   - What is the logical flow or sequence of information?

2. **Complete Content Coverage**:
   - All main topics, themes, and subjects covered throughout
   - Every key concept, skill, or piece of information presented
   - All tools, techniques, or methods demonstrated
   - Complete list of visual elements, objects, or items shown

3. **Detailed Visual Analysis**:
   - Comprehensive description of all visual content
   - All text, labels, UI elements, or on-screen information
   - Complete inventory of objects, tools, or items visible
   - Full description of diagrams, charts, or visual aids

4. **Educational Content**:
   - All steps, instructions, or procedures shown
   - Complete workflow or process demonstrated
   - All skills, techniques, or knowledge taught
   - Full context and background information

5. **Comprehensive Understanding**:
   - Complete understanding of what the video teaches or demonstrates
   - Full context of the content and its purpose
   - All important details and nuances throughout
   - Complete picture of the video's value and content

Be EXTREMELY comprehensive, detailed, and thorough. Cover every aspect of the video content. This analysis will be used to generate summaries and help users understand the complete video."""
        
        synthesis_response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that synthesizes multiple video segment analyses into a comprehensive understanding of the entire video."},
                {"role": "user", "content": synthesis_prompt}
            ],
            max_completion_tokens=1500,
            temperature=0.7
        )
        
        visual_analysis = synthesis_response.choices[0].message.content
        logger.info(f"Comprehensive visual analysis complete: {len(visual_analysis)} chars (from {len(all_analyses)} batches)")
        return visual_analysis
        
    except Exception as e:
        logger.error(f"Visual analysis failed: {str(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return ""


def extract_product_links(frame_paths: List[str], transcript: str = "", visual_analysis: str = "") -> List[Dict[str, str]]:
    """
    Extract product links from video frames using GPT-4 Vision
    Runs separately for parallelization
    
    TODO: Move to separate Lambda function for better parallelization and scalability
    This would allow product extraction to run independently and not block main processing
    
    Returns: List of products with name, description, and link
    """
    if not frame_paths:
        logger.warning("No frames provided for product link extraction")
        return []
    
    logger.info(f"Extracting product links from {len(frame_paths)} frames...")
    
    try:
        import base64
        client = get_openai_client()
        
        # Prepare base64 encoded frames (use key frames or sample)
        base64_frames = []
        for frame_path in frame_paths[:10]:  # Limit to 10 frames for product detection
            with open(frame_path, 'rb') as img_file:
                base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
        
        if not base64_frames:
            logger.warning("No frames encoded for product extraction")
            return []
        
        # Build prompt for product detection
        content = [
            {
                "type": "text",
                "text": f"""Analyze these video frames and identify any products, items, tools, apps, software, or services shown or mentioned.

For each product/item you identify, provide:
1. Product name (e.g., "iPhone 15 Pro", "VS Code", "Figma", "Notion")
2. Brief description (what it is/what it's used for)
3. Official website/product page URL (if you can identify it)
4. Category (e.g., "Hardware", "Software", "App", "Service", "Tool")

Focus on:
- Physical products visible in the video
- Software applications shown on screen
- Tools or services mentioned or demonstrated
- Brands or products being reviewed/demonstrated

If you cannot find a specific product URL, try to provide:
- Official website (e.g., apple.com for iPhone)
- Product page if identifiable
- App store link if it's a mobile app
- GitHub link if it's open source software

Format your response as JSON:
{{
  "products": [
    {{
      "name": "Product Name",
      "description": "Brief description",
      "url": "https://official-url.com/product",
      "category": "Hardware|Software|App|Service|Tool"
    }}
  ]
}}

If no products are found, return: {{"products": []}}"""
            }
        ]
        
        # Add frames
        for frame in base64_frames:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{frame}"
                }
            })
        
        # Add transcript and visual analysis context if available
        if transcript or visual_analysis:
            context_text = ""
            if transcript:
                context_text += f"\n\nAudio Transcript (first 2000 chars):\n{transcript[:2000]}"
            if visual_analysis:
                context_text += f"\n\nVisual Analysis:\n{visual_analysis[:1000]}"
            
            content[0]["text"] += context_text
        
        # Call GPT-4 Vision
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that identifies products, tools, and services in videos and provides official links when possible. Always respond with valid JSON."},
                {"role": "user", "content": content}
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=1000,
            temperature=0.7
        )
        
        result = json.loads(response.choices[0].message.content)
        products = result.get("products", [])
        
        # Validate and clean products
        validated_products = []
        for product in products:
            if isinstance(product, dict):
                name = product.get("name", "").strip()
                url = product.get("url", "").strip()
                
                # Only include products with name and valid URL
                if name and url and url.startswith("http"):
                    validated_products.append({
                        "name": name[:100],  # Limit name length
                        "description": product.get("description", "")[:200],  # Limit description
                        "url": url[:500],  # Limit URL length
                        "category": product.get("category", "Other")[:50]
                    })
        
        logger.info(json.dumps({
            "event": "product_links_extracted",
            "product_count": len(validated_products),
            "products": [p["name"] for p in validated_products[:5]]  # Log first 5
        }))
        
        return validated_products
        
    except Exception as e:
        logger.error(json.dumps({
            "event": "product_extraction_failed",
            "error": str(e),
            "error_type": type(e).__name__
        }))
        import traceback
        logger.error(f"Product extraction traceback: {traceback.format_exc()}")
        return []


def extract_recipe(frame_paths: List[str], transcript: str = "", visual_analysis: str = "", summary: str = "") -> Optional[Dict[str, Any]]:
    """
    Extract recipe from food-related videos using GPT-4 Vision
    Detects if video is food-related and extracts complete recipe with ingredients and instructions
    
    Returns: Recipe dictionary or None if not a food video
    """
    if not frame_paths:
        logger.warning("No frames provided for recipe extraction")
        return None
    
    logger.info(f"Extracting recipe from {len(frame_paths)} frames...")
    
    try:
        import base64
        client = get_openai_client()
        
        # Prepare base64 encoded frames (use more frames for recipe extraction)
        base64_frames = []
        for frame_path in frame_paths[:15]:  # Use more frames for recipe analysis
            with open(frame_path, 'rb') as img_file:
                base64_frames.append(base64.b64encode(img_file.read()).decode('utf-8'))
        
        if not base64_frames:
            logger.warning("No frames encoded for recipe extraction")
            return None
        
        # Build prompt for recipe detection and extraction
        content = [
            {
                "type": "text",
                "text": f"""Analyze these video frames to determine if this is a food-related video (cooking, baking, recipe tutorial, food preparation, etc.).

If this IS a food-related video, extract the complete recipe with:
1. Recipe name
2. Description
3. Servings (if mentioned)
4. Prep time, cook time, total time (if mentioned)
5. Difficulty level (easy/medium/hard)
6. Cuisine type (if mentioned)
7. Complete list of ingredients with amounts and units
8. Step-by-step cooking instructions
9. Any tips or notes

For ingredients, extract:
- Ingredient name
- Amount (e.g., "2", "1/2", "3/4")
- Unit (e.g., "cups", "tablespoons", "grams", "pieces")
- Any special notes (e.g., "chopped", "at room temperature")

For instructions, extract:
- Step number
- Detailed instruction
- Duration/time if mentioned
- Temperature if mentioned (e.g., "350°F", "180°C")

Format your response as JSON:
{{
  "isFoodVideo": true/false,
  "recipe": {{
    "recipeName": "Name of the recipe",
    "description": "Brief description of the dish",
    "servings": 4,
    "prepTime": "15 minutes",
    "cookTime": "30 minutes",
    "totalTime": "45 minutes",
    "difficulty": "easy|medium|hard",
    "cuisine": "Italian|Mexican|Asian|etc.",
    "ingredients": [
      {{
        "name": "Ingredient name",
        "amount": "2",
        "unit": "cups",
        "notes": "chopped"
      }}
    ],
    "instructions": [
      {{
        "stepNumber": 1,
        "instruction": "Detailed step-by-step instruction",
        "duration": "5 minutes",
        "temperature": "350°F"
      }}
    ],
    "tips": ["Tip 1", "Tip 2"]
  }}
}}

If this is NOT a food-related video, return:
{{
  "isFoodVideo": false
}}

Be thorough and extract ALL ingredients and steps shown in the video."""
            }
        ]
        
        # Add frames
        for frame in base64_frames:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{frame}"
                }
            })
        
        # Add transcript, visual analysis, and summary context if available
        if transcript or visual_analysis or summary:
            context_text = ""
            if transcript:
                context_text += f"\n\nAudio Transcript (first 3000 chars):\n{transcript[:3000]}"
            if visual_analysis:
                context_text += f"\n\nVisual Analysis:\n{visual_analysis[:1500]}"
            if summary:
                context_text += f"\n\nVideo Summary:\n{summary[:500]}"
            
            content[0]["text"] += context_text
        
        # Call GPT-4 Vision
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert chef and recipe analyzer. You can identify food-related videos and extract complete, detailed recipes with precise ingredients and step-by-step instructions. Always respond with valid JSON."},
                {"role": "user", "content": content}
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=3000,  # More tokens for detailed recipes
            temperature=0.7
        )
        
        result = json.loads(response.choices[0].message.content)
        
        # Check if it's a food video
        if not result.get("isFoodVideo", False):
            logger.info("Video is not food-related, skipping recipe extraction")
            return None
        
        recipe = result.get("recipe")
        if not recipe:
            logger.warning("Food video detected but no recipe extracted")
            return None
        
        # Validate recipe structure
        if not recipe.get("recipeName") or not recipe.get("ingredients") or not recipe.get("instructions"):
            logger.warning("Recipe missing required fields")
            return None
        
        # Ensure ingredients and instructions are lists
        if not isinstance(recipe.get("ingredients"), list):
            recipe["ingredients"] = []
        if not isinstance(recipe.get("instructions"), list):
            recipe["instructions"] = []
        
        logger.info(json.dumps({
            "event": "recipe_extracted",
            "recipe_name": recipe.get("recipeName"),
            "ingredient_count": len(recipe.get("ingredients", [])),
            "instruction_count": len(recipe.get("instructions", []))
        }))
        
        return recipe
        
    except Exception as e:
        logger.error(json.dumps({
            "event": "recipe_extraction_failed",
            "error": str(e),
            "error_type": type(e).__name__
        }))
        import traceback
        logger.error(f"Recipe extraction traceback: {traceback.format_exc()}")
        return None


def generate_summary_and_keypoints(
    transcript: str,
    visual_analysis: str,
    metadata: Dict[str, Any],
    is_screen_recording: bool = False,
    extracted_text: str = ""
) -> Dict[str, Any]:
    """
    Generate comprehensive summary and key points using GPT-4
    Combines audio transcription and visual analysis
    Enhanced for screen recordings with OCR text
    """
    logger.info("Generating summary and key points...")
    
    try:
        client = get_openai_client()
        
        # Build prompt based on video type
        if is_screen_recording and extracted_text:
            prompt = f"""
You are analyzing a screen recording video (tutorial/how-to content). Here's the information:

TITLE: {metadata.get('title', 'Unknown')}
DURATION: {metadata.get('duration', 0)} seconds

AUDIO TRANSCRIPTION:
{transcript[:8000] if transcript else "No audio transcription available"}

VISUAL ANALYSIS:
{visual_analysis if visual_analysis else "No visual analysis available"}

EXTRACTED TEXT FROM SCREEN (OCR):
{extracted_text[:2000] if extracted_text else "No text extracted"}

This is a screen recording showing a tutorial or demonstration. Focus on:
- UI elements and interactions shown
- Step-by-step processes demonstrated
- Tools or apps being used
- Key actions and workflows
- Text content visible on screen

Based on the comprehensive analysis above, provide a DETAILED summary:

1. **Summary** (3-5 sentences, 100-150 words): 
   - Provide a comprehensive summary that captures the complete tutorial content
   - Describe what is being taught or demonstrated
   - Explain the purpose, workflow, and key outcomes
   - Include important details about tools, processes, and techniques shown
   - Be thorough and informative

2. **Key Points** (5-8 points, each 20-40 words):
   - List all major steps, processes, or techniques demonstrated
   - Include actionable information and important details
   - Cover all significant aspects of the tutorial
   - Be comprehensive and detailed

3. **Tags** (8-15 relevant tags, lowercase, hyphenated):
   - Main topics/subjects covered
   - Tools, apps, or technologies mentioned
   - Skills or concepts taught
   - Categories or genres
   - Key terms from the content
   - Specific features or functions demonstrated

Format your response as JSON:
{{
  "title": "A clear, descriptive title for this tutorial/screen recording",
  "summary": "Your comprehensive summary here",
  "keyPoints": ["Step 1 or key point", "Step 2 or key point", ...],
  "tags": ["tag1", "tag2", "tag3", ...]
}}
"""
        else:
            prompt = f"""
You are analyzing a video. Here's the information:

TITLE: {metadata.get('title', 'Unknown')}
DURATION: {metadata.get('duration', 0)} seconds

AUDIO TRANSCRIPTION:
{transcript[:8000] if transcript else "No audio transcription available"}

VISUAL ANALYSIS:
{visual_analysis if visual_analysis else "No visual analysis available"}

Based on the comprehensive analysis above, provide a DETAILED summary:

1. **Summary** (4-6 sentences, 120-180 words):
   - Provide a comprehensive summary that captures the complete video content
   - Describe what is shown, discussed, or demonstrated
   - Explain the main topics, themes, and purpose
   - Include important details about visual content, actions, and information presented
   - Be thorough, informative, and detailed

2. **Key Points** (6-10 points, each 25-50 words):
   - List all major topics, concepts, or takeaways
   - Include important details and insights
   - Cover all significant aspects of the video
   - Be comprehensive and detailed

3. **Tags** (10-15 relevant tags, lowercase, hyphenated):
   - Main topics/subjects covered
   - Tools, apps, or technologies mentioned
   - Skills or concepts discussed
   - Categories or genres
   - Key terms from the content
   - Specific elements or features shown

Format your response as JSON:
{{
  "title": "A clear, descriptive title for this video",
  "summary": "Your comprehensive summary here",
  "keyPoints": ["Point 1", "Point 2", "Point 3", ...],
  "tags": ["tag1", "tag2", "tag3", ...]
}}
"""
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert video analyst that creates comprehensive, detailed, and informative video summaries. Always provide thorough analysis covering all aspects of the video content."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=2000,  # Increased for more detailed analysis
            temperature=0.7
        )
        
        result = json.loads(response.choices[0].message.content)
        
        tags = result.get('tags', [])
        # Ensure tags are a list and normalize them
        if isinstance(tags, str):
            tags = [tag.strip() for tag in tags.split(',')]
        elif not isinstance(tags, list):
            tags = []
        
        # Normalize tags: lowercase, remove extra spaces, limit length
        normalized_tags = []
        for tag in tags[:15]:  # Limit to 15 tags max
            if isinstance(tag, str):
                tag = tag.strip().lower()
                # Replace spaces with hyphens for multi-word tags
                tag = tag.replace(' ', '-')
                # Remove special characters except hyphens
                tag = re.sub(r'[^a-z0-9\-]', '', tag)
                if tag and len(tag) <= 30:  # Max 30 chars per tag
                    normalized_tags.append(tag)
        
        logger.info(f"Summary generated: {len(result.get('summary', ''))} chars, {len(result.get('keyPoints', []))} points, {len(normalized_tags)} tags")
        
        return {
            'title': result.get('title', metadata.get('title', 'Unknown')),
            'summary': result.get('summary', ''),
            'keyPoints': result.get('keyPoints', []),
            'tags': normalized_tags
        }
    except Exception as e:
        logger.error(f"Summary generation failed: {str(e)}")
        # Fallback response
        return {
            'title': metadata.get('title', 'Video Summary'),
            'summary': f"This video discusses: {transcript[:200]}..." if transcript else "No summary available",
            'keyPoints': ["Unable to generate key points"],
            'tags': []
        }


# ---------- DynamoDB Helper Functions ----------

def get_dynamodb_client():
    """Get DynamoDB client"""
    return boto3.client('dynamodb', region_name=S3_REGION)

def save_job_status(job_id: str, status: str, result: Dict[str, Any] = None, error: str = None):
    """Save job status to DynamoDB
    
    Note: DynamoDB has a 400KB item size limit. To avoid exceeding this:
    - Thumbnails are stored in S3 (URLs only in DynamoDB)
    - Summary is limited to 2-3 lines
    - Large fields are truncated if needed
    """
    try:
        dynamodb = get_dynamodb_client()
        
        # Prepare result with size optimizations
        result_data = None
        if result:
            # Create a copy to avoid modifying original
            result_copy = result.copy()
            
            # Ensure summary is short (already limited in generation, but double-check)
            if 'summary' in result_copy and result_copy['summary']:
                summary = result_copy['summary']
                # Limit to 300 chars
                if len(summary) > 300:
                    result_copy['summary'] = summary[:297] + '...'
            
            # Transcript is stored in S3 (transcriptUrl), not in DynamoDB
            # Remove any transcript field if present (should only be transcriptUrl)
            if 'transcript' in result_copy:
                # Only keep transcript if transcriptUrl is missing (fallback case)
                if 'transcriptUrl' not in result_copy or not result_copy['transcriptUrl']:
                    # This is a fallback - transcript wasn't uploaded to S3
                    # Truncate it for DynamoDB
                    transcript = result_copy['transcript']
                    max_transcript_for_db = 10000  # Safe limit for DynamoDB
                    if len(transcript) > max_transcript_for_db:
                        result_copy['transcript'] = transcript[:max_transcript_for_db] + "..."
                        logger.warning(f"Transcript truncated for DynamoDB fallback: {len(transcript)} -> {max_transcript_for_db} chars")
                else:
                    # Transcript is in S3, remove from DynamoDB to save space
                    result_copy.pop('transcript', None)
            
            # Ensure tags are preserved (they're small and important for search)
            if 'tags' in result_copy:
                tags = result_copy['tags']
                if not isinstance(tags, list):
                    result_copy['tags'] = []
                else:
                    # Ensure tags are strings and not too long
                    result_copy['tags'] = [str(tag)[:50] for tag in tags[:20]]  # Max 20 tags, 50 chars each
                    logger.info(f"Tags preserved for DynamoDB: {len(result_copy['tags'])} tags")
            else:
                result_copy['tags'] = []
                logger.warning("No tags found in result, setting empty array")
            
            # Thumbnails should already be S3 URLs (not base64), but verify
            if 'thumbnails' in result_copy and result_copy['thumbnails']:
                # Ensure thumbnails are URLs, not base64 data
                thumbnails = result_copy['thumbnails']
                if thumbnails and len(thumbnails) > 0:
                    # Check if first thumbnail is base64 (starts with data:)
                    if thumbnails[0].startswith('data:'):
                        logger.warning("Thumbnails are base64, should be S3 URLs. Skipping thumbnails in DynamoDB.")
                        # Remove thumbnails from DynamoDB to save space
                        result_copy.pop('thumbnails', None)
                    else:
                        # Thumbnails are S3 URLs - keep them!
                        logger.info(json.dumps({
                            "event": "thumbnails_preserved",
                            "job_id": job_id,
                            "thumbnail_count": len(thumbnails),
                            "thumbnails": thumbnails[:3]  # Log first 3 for debugging
                        }))
            
            # Convert to JSON and check size
            result_json = json.dumps(result_copy)
            result_size_kb = len(result_json.encode('utf-8')) / 1024
            
            # If result is too large, truncate fields further (but preserve tags - they're small)
            if result_size_kb > 350:  # Leave room for other fields
                logger.warning(f"Result size ({result_size_kb:.1f}KB) approaching limit, truncating fields")
                if 'summary' in result_copy:
                    result_copy['summary'] = result_copy['summary'][:200] + '...'
                # Transcript should be in S3 (transcriptUrl), but if fallback transcript exists, truncate it
                if 'transcript' in result_copy and result_copy['transcript']:
                    transcript = result_copy['transcript']
                    if len(transcript) > 10000:
                        result_copy['transcript'] = transcript[:10000] + "..."
                        logger.warning(f"Transcript further truncated: {len(transcript)} -> 10000 chars")
                # Tags are small, keep them - but limit if somehow huge
                if 'tags' in result_copy and len(result_copy['tags']) > 20:
                    result_copy['tags'] = result_copy['tags'][:20]
                    logger.warning(f"Tags limited to 20 for DynamoDB")
                
                # Products are small (just URLs and names), keep them but limit count
                if 'products' in result_copy and isinstance(result_copy['products'], list):
                    if len(result_copy['products']) > 20:
                        result_copy['products'] = result_copy['products'][:20]
                        logger.warning(f"Products limited to 20 for DynamoDB")
                
                result_json = json.dumps(result_copy)
            
            result_data = result_json
        
        item = {
            'jobId': {'S': job_id},
            'status': {'S': status},
            'createdAt': {'S': datetime.utcnow().isoformat()},
            'updatedAt': {'S': datetime.utcnow().isoformat()}
        }
        
        # Extract products to separate field before saving result
        products_data = None
        if result_data:
            result_dict_for_products = json.loads(result_data)
            if 'products' in result_dict_for_products and result_dict_for_products['products']:
                products_list = result_dict_for_products['products']
                # Store products as separate field (remove from result to avoid duplication)
                products_json = json.dumps(products_list)
                item['products'] = {'S': products_json}
                # Remove products from result JSON
                result_dict_for_products.pop('products', None)
                result_data = json.dumps(result_dict_for_products)
                logger.info(json.dumps({
                    "event": "products_extracted_to_separate_field",
                    "job_id": job_id,
                    "product_count": len(products_list)
                }))
        
        if result_data:
            item['result'] = {'S': result_data}
        
        if error:
            # Limit error message size
            error_msg = error[:1000] if len(error) > 1000 else error
            item['error'] = {'S': error_msg}
        
        # Check total item size before saving
        item_size = sum(len(str(v).encode('utf-8')) for v in item.values()) / 1024
        if item_size > 400:
            logger.error(f"Item size ({item_size:.1f}KB) exceeds DynamoDB limit (400KB)")
            # Try to reduce size by removing/truncating large fields
            if result_data:
                result_dict = json.loads(result_data)
                
                # Save thumbnails URLs before any modifications (they're small and needed by frontend)
                thumbnails_backup = result_dict.get('thumbnails', [])
                
                # Remove transcript if present (should be in S3 via transcriptUrl)
                # Only keep if transcriptUrl is missing (fallback)
                if 'transcript' in result_dict:
                    if 'transcriptUrl' not in result_dict or not result_dict['transcriptUrl']:
                        # Fallback: truncate transcript
                        transcript = result_dict['transcript']
                        if len(transcript) > 5000:
                            result_dict['transcript'] = transcript[:5000] + "..."
                            logger.warning(f"Transcript truncated to 5KB for DynamoDB fallback")
                    else:
                        # Remove transcript, it's in S3
                        result_dict.pop('transcript', None)
                
                # Truncate other large fields if needed
                if 'summary' in result_dict and len(result_dict['summary']) > 1000:
                    result_dict['summary'] = result_dict['summary'][:1000] + "..."
                
                if 'visualAnalysis' in result_dict and len(result_dict['visualAnalysis']) > 2000:
                    result_dict['visualAnalysis'] = result_dict['visualAnalysis'][:2000] + "..."
                
                # Limit keyPoints array size
                if 'keyPoints' in result_dict and isinstance(result_dict['keyPoints'], list):
                    if len(result_dict['keyPoints']) > 20:
                        result_dict['keyPoints'] = result_dict['keyPoints'][:20]
                
                # Re-add thumbnails (they're just URLs, small strings)
                result_dict['thumbnails'] = thumbnails_backup
                
                # Extract products and recipe before recalculating size (they will be in separate fields)
                products_backup = result_dict.pop('products', [])
                recipe_backup = result_dict.pop('recipe', None)
                
                # Recalculate size (without products and recipe, they're in separate fields)
                result_data = json.dumps(result_dict)
                item['result'] = {'S': result_data}
                
                # Add products as separate field
                if products_backup:
                    products_json = json.dumps(products_backup)
                    item['products'] = {'S': products_json}
                
                # Add recipe as separate field
                if recipe_backup:
                    recipe_json = json.dumps(recipe_backup)
                    item['recipe'] = {'S': recipe_json}
                    logger.info(json.dumps({
                        "event": "recipe_saved_to_separate_field",
                        "job_id": job_id,
                        "recipe_name": recipe_backup.get('recipeName', 'Unknown') if isinstance(recipe_backup, dict) else 'Unknown'
                    }))
                
                item_size = sum(len(str(v).encode('utf-8')) for v in item.values()) / 1024
                
                # Only remove thumbnails as last resort if still too large
                if item_size > 400:
                    logger.warning(f"Item still too large ({item_size:.1f}KB) after truncation, removing thumbnails as last resort")
                    result_dict.pop('thumbnails', None)
                    result_data = json.dumps(result_dict)
                    item['result'] = {'S': result_data}
                
                # Ensure tags are preserved (they're small and important)
                if 'tags' not in result_dict:
                    result_dict['tags'] = []
                
                # Final save with preserved thumbnails and tags
                result_data = json.dumps(result_dict)
                item['result'] = {'S': result_data}
                
                # Ensure products are in separate field
                if products_backup:
                    products_json = json.dumps(products_backup)
                    item['products'] = {'S': products_json}
                
                logger.info(json.dumps({
                    "event": "dynamodb_result_saved",
                    "job_id": job_id,
                    "thumbnail_count": len(result_dict.get('thumbnails', [])),
                    "tag_count": len(result_dict.get('tags', [])),
                    "product_count": len(products_backup),
                    "has_thumbnails": 'thumbnails' in result_dict and len(result_dict.get('thumbnails', [])) > 0,
                    "has_products": len(products_backup) > 0,
                    "products_in_separate_field": True
                }))
        
        dynamodb.put_item(
            TableName=DYNAMODB_TABLE_NAME,
            Item=item
        )
        logger.info(json.dumps({
            "event": "job_status_saved",
            "job_id": job_id,
            "status": status
        }))
    except Exception as e:
        logger.error(json.dumps({
            "event": "dynamodb_save_failed",
            "job_id": job_id,
            "error": str(e)
        }))

def get_all_jobs(status_filter: str = None) -> List[Dict[str, Any]]:
    """Get all jobs from DynamoDB, optionally filtered by status"""
    try:
        dynamodb = get_dynamodb_client()
        
        # Scan the entire table
        scan_params = {
            'TableName': DYNAMODB_TABLE_NAME
        }
        
        # If status filter is provided, use FilterExpression
        if status_filter:
            scan_params['FilterExpression'] = '#status = :status'
            scan_params['ExpressionAttributeNames'] = {'#status': 'status'}
            scan_params['ExpressionAttributeValues'] = {':status': {'S': status_filter}}
        
        all_jobs = []
        last_evaluated_key = None
        
        # Handle pagination
        while True:
            if last_evaluated_key:
                scan_params['ExclusiveStartKey'] = last_evaluated_key
            
            response = dynamodb.scan(**scan_params)
            
            # Process items
            for item in response.get('Items', []):
                job = {
                    'jobId': item['jobId']['S'],
                    'status': item['status']['S'],
                    'createdAt': item.get('createdAt', {}).get('S'),
                    'updatedAt': item.get('updatedAt', {}).get('S')
                }
                
                if 'result' in item:
                    try:
                        job['result'] = json.loads(item['result']['S'])
                    except:
                        pass
                
                # Add products from separate field if available
                if 'products' in item:
                    try:
                        products_json = item['products']['S']
                        products = json.loads(products_json)
                        # Ensure products is a list
                        if not isinstance(products, list):
                            products = [products] if products else []
                        
                        logger.info(json.dumps({
                            "event": "products_loaded_from_dynamodb",
                            "job_id": job['jobId'],
                            "product_count": len(products),
                            "products": [p.get("name", "unknown") for p in products[:3]] if products else []
                        }))
                        
                        if 'result' in job and job['result']:
                            job['result']['products'] = products
                        else:
                            job['result'] = {'products': products}
                    except Exception as e:
                        logger.error(json.dumps({
                            "event": "products_parse_failed",
                            "job_id": job['jobId'],
                            "error": str(e),
                            "products_raw": item['products']['S'][:200] if 'products' in item else "N/A"
                        }))
                
                # Add recipe from separate field if available
                if 'recipe' in item:
                    try:
                        recipe_json = item['recipe']['S']
                        recipe = json.loads(recipe_json)
                        
                        logger.info(json.dumps({
                            "event": "recipe_loaded_from_dynamodb",
                            "job_id": job['jobId'],
                            "recipe_name": recipe.get('recipeName', 'Unknown') if isinstance(recipe, dict) else 'Unknown'
                        }))
                        
                        if 'result' in job and job['result']:
                            job['result']['recipe'] = recipe
                        else:
                            job['result'] = {'recipe': recipe}
                    except Exception as e:
                        logger.error(json.dumps({
                            "event": "recipe_parse_failed",
                            "job_id": job['jobId'],
                            "error": str(e),
                            "recipe_raw": item['recipe']['S'][:200] if 'recipe' in item else "N/A"
                        }))
                
                if 'error' in item:
                    job['error'] = item['error']['S']
                
                all_jobs.append(job)
            
            # Check if there are more items
            last_evaluated_key = response.get('LastEvaluatedKey')
            if not last_evaluated_key:
                break
        
        # Sort by createdAt (newest first)
        all_jobs.sort(key=lambda x: x.get('createdAt', ''), reverse=True)
        
        logger.info(f"Retrieved {len(all_jobs)} jobs from DynamoDB" + (f" (filtered by status: {status_filter})" if status_filter else ""))
        return all_jobs
        
    except Exception as e:
        logger.error(json.dumps({
            "event": "dynamodb_scan_failed",
            "status_filter": status_filter,
            "error": str(e)
        }))
        return []


def generate_job_id_from_s3(bucket: str, key: str) -> str:
    """
    Generate a deterministic job ID from S3 bucket and key
    This ensures the same S3 object always gets the same job ID
    """
    # Create a hash from bucket + key
    combined = f"{bucket}/{key}"
    hash_obj = hashlib.sha256(combined.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()[:16]  # Use first 16 chars of hash
    return f"job-{hash_hex}"


def find_existing_job_by_s3_url(s3_url: str) -> Optional[str]:
    """
    Find existing job ID for an S3 URL by scanning DynamoDB
    Returns job_id if found, None otherwise
    """
    try:
        # Parse S3 URL to get bucket and key
        if s3_url.startswith("s3://"):
            # s3://bucket/key format
            parts = s3_url.replace("s3://", "").split("/", 1)
            if len(parts) == 2:
                bucket, key = parts
            else:
                return None
        elif "amazonaws.com" in s3_url:
            # https://bucket.s3.region.amazonaws.com/key format
            parsed = urlparse(s3_url)
            bucket = parsed.netloc.split('.')[0]
            key = parsed.path.lstrip('/')
        else:
            return None
        
        # Generate deterministic job ID
        deterministic_job_id = generate_job_id_from_s3(bucket, key)
        
        # Check if job exists
        existing_job = get_job_status(deterministic_job_id)
        if existing_job:
            logger.info(json.dumps({
                "event": "existing_job_found",
                "s3_url": s3_url,
                "job_id": deterministic_job_id,
                "status": existing_job.get('status')
            }))
            return deterministic_job_id
        
        return None
    except Exception as e:
        logger.error(json.dumps({
            "event": "find_existing_job_failed",
            "s3_url": s3_url,
            "error": str(e)
        }))
        return None


def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
    """Get specific job status from DynamoDB (kept for backward compatibility)"""
    try:
        dynamodb = get_dynamodb_client()
        response = dynamodb.get_item(
            TableName=DYNAMODB_TABLE_NAME,
            Key={'jobId': {'S': job_id}}
        )
        
        if 'Item' not in response:
            return None
        
        item = response['Item']
        result = {
            'jobId': item['jobId']['S'],
            'status': item['status']['S'],
            'createdAt': item.get('createdAt', {}).get('S'),
            'updatedAt': item.get('updatedAt', {}).get('S')
        }
        
        if 'result' in item:
            result['result'] = json.loads(item['result']['S'])
        
        # Add products from separate field if available
        if 'products' in item:
            try:
                products_json = item['products']['S']
                products = json.loads(products_json)
                # Ensure products is a list
                if not isinstance(products, list):
                    products = [products] if products else []
                
                logger.info(json.dumps({
                    "event": "products_loaded_from_dynamodb",
                    "job_id": result['jobId'],
                    "product_count": len(products)
                }))
                
                if 'result' in result and result['result']:
                    result['result']['products'] = products
                else:
                    result['result'] = {'products': products}
            except Exception as e:
                        logger.error(json.dumps({
                            "event": "products_parse_failed",
                            "job_id": result['jobId'],
                            "error": str(e),
                            "products_raw": item['products']['S'][:200] if 'products' in item else "N/A"
                        }))
        
        # Add recipe from separate field if available
        if 'recipe' in item:
            try:
                recipe_json = item['recipe']['S']
                recipe = json.loads(recipe_json)
                
                logger.info(json.dumps({
                    "event": "recipe_loaded_from_dynamodb",
                    "job_id": result['jobId'],
                    "recipe_name": recipe.get('recipeName', 'Unknown') if isinstance(recipe, dict) else 'Unknown'
                }))
                
                if 'result' in result and result['result']:
                    result['result']['recipe'] = recipe
                else:
                    result['result'] = {'recipe': recipe}
            except Exception as e:
                logger.error(json.dumps({
                    "event": "recipe_parse_failed",
                    "job_id": result['jobId'],
                    "error": str(e),
                    "recipe_raw": item['recipe']['S'][:200] if 'recipe' in item else "N/A"
                }))
        
        if 'error' in item:
            result['error'] = item['error']['S']
        
        return result
    except Exception as e:
        logger.error(json.dumps({
            "event": "dynamodb_get_failed",
            "job_id": job_id,
            "error": str(e)
        }))
        return None

def process_video_async(job_id: str, video_url: str, extract_visual: bool, extract_audio: bool):
    """Process video asynchronously and save result to DynamoDB"""
    try:
        logger.info(json.dumps({
            "event": "async_processing_start",
            "job_id": job_id,
            "video_url": video_url
        }))
        
        # Update status to processing
        save_job_status(job_id, "processing")
        
        # Run the actual processing (extract the processing logic)
        result = process_video_sync(video_url, extract_visual, extract_audio, job_id=job_id)
        
        # Save successful result
        save_job_status(job_id, "completed", result=result)
        
        logger.info(json.dumps({
            "event": "async_processing_complete",
            "job_id": job_id
        }))
    except Exception as e:
        logger.error(json.dumps({
            "event": "async_processing_failed",
            "job_id": job_id,
            "error": str(e)
        }))
        import traceback
        error_traceback = traceback.format_exc()
        save_job_status(job_id, "failed", error=f"{str(e)}\n{traceback.format_exc()}")

def process_video_sync(video_url: str, extract_visual: bool, extract_audio: bool, job_id: str = None) -> Dict[str, Any]:
    """
    Synchronous video processing logic
    Extracted from lambda_handler for reuse in async processing
    
    Args:
        video_url: URL or S3 path to the video
        extract_visual: Whether to extract visual analysis
        extract_audio: Whether to extract audio transcription
        job_id: Optional job ID for thumbnail organization (used for S3 folder structure)
    """
    # Use provided job_id or generate a unique ID for this processing session
    req_id = job_id if job_id else f"job-{uuid.uuid4()}"
    platform = detect_platform(video_url)
    
    # Create temp directory
    with tempfile.TemporaryDirectory() as temp_dir:
        logger.info(f"Working directory: {temp_dir}")
        
        transcript = ""
        metadata = {}
        orientation = "horizontal"
        is_screen_recording = False
        extracted_text = ""
        
        # Step 1: Download video
        if platform == 'S3':
            download_result = download_from_s3(video_url, temp_dir)
            metadata = download_result['metadata']
            
            # Extract audio if needed
            if extract_audio and download_result.get('video_path'):
                try:
                    import subprocess
                    audio_path = os.path.join(temp_dir, 'audio.mp3')
                    subprocess.run([
                        'ffmpeg', '-i', download_result['video_path'],
                        '-vn', '-acodec', 'libmp3lame', '-ab', '192k',
                        '-y', audio_path
                    ], check=True, capture_output=True)
                    if os.path.exists(audio_path):
                        transcript = transcribe_audio(audio_path)
                except Exception as e:
                    logger.warning(f"Audio extraction failed: {e}")
        elif platform == 'YouTube':
            video_id = extract_youtube_id(video_url)
            
            if video_id:
                if extract_audio:
                    transcript = get_youtube_transcript(video_id)
                    if transcript:
                        logger.info("Got YouTube transcript without download")
                
                yt_metadata = get_youtube_metadata(video_id)
                if yt_metadata:
                    metadata = yt_metadata
            
            try:
                download_result = download_youtube_video(video_url, temp_dir)
                if not metadata:
                    metadata = download_result['metadata']
            except Exception as e:
                logger.error(f"YouTube download failed: {e}")
                if transcript:
                    download_result = {'video_path': None, 'metadata': metadata}
                else:
                    raise
        else:
            download_result = download_video(video_url, temp_dir)
            metadata = download_result['metadata']
            
            if extract_audio and download_result.get('audio_path'):
                transcript = transcribe_audio(download_result['audio_path'])
        
        # Step 2: Detect orientation
        if download_result.get('video_path'):
            orientation = detect_video_orientation(download_result['video_path'])
            is_vertical = orientation == 'vertical'
        else:
            is_vertical = False
        
        # Step 3: Extract frames
        visual_analysis = ""
        frames = []
        key_frames = []
        thumbnails = []
        
        if extract_visual and download_result.get('video_path'):
            frames = extract_frames(
                download_result['video_path'],
                temp_dir,
                interval=FRAME_EXTRACT_INTERVAL,
                is_vertical=is_vertical,
                is_screen_recording=False,
                max_frames=None
            )
            
            if frames:
                # Step 4: Detect if screen recording
                is_screen_recording = detect_screen_recording(download_result['video_path'], frames)
                
                # Step 5 & 6: For screen recordings, combine OCR and visual analysis
                if is_screen_recording:
                    extracted_text, visual_analysis = extract_text_and_analyze_frames(frames)
                else:
                    extracted_text = ""
                    visual_analysis = analyze_frames_with_vision(frames)
                
                # Step 7: Select 3 most important frames using AI
                logger.info(f"Selecting key frames for thumbnails from {len(frames)} total frames...")
                key_frames = select_key_frames(frames, num_frames=3)
                logger.info(f"Selected {len(key_frames)} key frames: {key_frames}")
                
                # Step 8: Upload thumbnails to S3 (to avoid DynamoDB size limits)
                if key_frames:
                    thumbnails = upload_thumbnails_to_s3(key_frames, req_id)
                    logger.info(json.dumps({
                        "event": "thumbnails_uploaded",
                        "job_id": req_id,
                        "count": len(thumbnails),
                        "urls": thumbnails
                    }))
                else:
                    logger.warning("No key frames selected, thumbnails will be empty")
                    thumbnails = []
        
        # Step 9: Generate summary
        result = generate_summary_and_keypoints(
            transcript,
            visual_analysis,
            metadata,
            is_screen_recording=is_screen_recording,
            extracted_text=extracted_text
        )
        
        # Step 10: Extract product links (separate prompt for parallelization)
        # TODO: Move product extraction to separate Lambda function for better parallelization
        # This would allow it to run independently and scale separately
        products = []
        if frames and extract_visual:
            try:
                # Use key frames if available, otherwise use sample frames
                product_frames = key_frames if key_frames else frames[:10]
                products = extract_product_links(
                    product_frames,
                    transcript=transcript[:2000] if transcript else "",
                    visual_analysis=visual_analysis[:1000] if visual_analysis else ""
                )
                logger.info(json.dumps({
                    "event": "products_extracted",
                    "job_id": req_id,
                    "product_count": len(products)
                }))
            except Exception as e:
                logger.error(json.dumps({
                    "event": "product_extraction_error",
                    "job_id": req_id,
                    "error": str(e)
                }))
                products = []
        
        # Add products to result
        if products:
            result['products'] = products
        
        # Step 11: Extract recipe if food-related video
        recipe = None
        if frames and extract_visual:
            try:
                # Use key frames if available, otherwise use sample frames
                recipe_frames = key_frames if key_frames else frames[:15]
                recipe = extract_recipe(
                    recipe_frames,
                    transcript=transcript[:3000] if transcript else "",
                    visual_analysis=visual_analysis[:1500] if visual_analysis else "",
                    summary=result.get('summary', '')[:500] if result.get('summary') else ""
                )
                if recipe:
                    logger.info(json.dumps({
                        "event": "recipe_extracted",
                        "job_id": req_id,
                        "recipe_name": recipe.get('recipeName', 'Unknown')
                    }))
                    result['recipe'] = recipe
            except Exception as e:
                logger.error(json.dumps({
                    "event": "recipe_extraction_error",
                    "job_id": req_id,
                    "error": str(e)
                }))
        
        # Log tags to verify they're generated
        tags_count = len(result.get('tags', []))
        logger.info(json.dumps({
            "event": "result_generated",
            "job_id": req_id,
            "has_tags": 'tags' in result,
            "tags_count": tags_count,
            "has_products": 'products' in result,
            "product_count": len(products),
            "tags": result.get('tags', [])[:5]  # Log first 5 tags
        }))
        
        # Limit summary length (for DynamoDB size limits, but allow more detail)
        if result.get('summary'):
            # Allow longer summaries (up to 500 chars) for better analysis
            if len(result['summary']) > 500:
                # Truncate but keep complete sentences
                summary_lines = result['summary'].split('. ')
                truncated = []
                char_count = 0
                for line in summary_lines:
                    if char_count + len(line) + 2 <= 497:  # +2 for '. '
                        truncated.append(line)
                        char_count += len(line) + 2
                    else:
                        break
                result['summary'] = '. '.join(truncated) + '.' if truncated else result['summary'][:497] + '...'
        
        # Add metadata to result
        result['orientation'] = orientation
        result['isScreenRecording'] = is_screen_recording
        
        # Upload transcript to S3 and store URL in result (like thumbnails)
        # This avoids DynamoDB size limits and allows full transcript storage
        if transcript:
            transcript_url = upload_transcript_to_s3(transcript, req_id)
            if transcript_url:
                result['transcriptUrl'] = transcript_url
                result['transcriptLength'] = len(transcript)
                logger.info(f"Transcript uploaded to S3: {transcript_url} ({len(transcript)} chars)")
            else:
                # Fallback: store truncated transcript in DynamoDB if S3 upload fails
                max_transcript_length = 10000
                result['transcript'] = transcript[:max_transcript_length] + "..." if len(transcript) > max_transcript_length else transcript
                logger.warning(f"Transcript S3 upload failed, storing truncated version in DynamoDB")
        else:
            result['transcriptUrl'] = None
            logger.info("No transcript available")
        
        # Add thumbnails (S3 URLs, not base64)
        if thumbnails:
            result['thumbnails'] = thumbnails
            logger.info(json.dumps({
                "event": "result_with_thumbnails",
                "thumbnail_count": len(thumbnails),
                "thumbnails": thumbnails
            }))
        else:
            logger.warning("No thumbnails to add to result")
        
        return result

# ---------- Main Lambda Handler ----------

def lambda_handler(event, context):
    """
    Lambda entry point - supports async processing with status polling
    
    For processing (POST /process):
    {
        "link": "https://youtube.com/watch?v=..." or "s3://bucket/key",
        "extract_visual": true (optional, default true),
        "extract_audio": true (optional, default true)
    }
    Returns: {"jobId": "uuid", "status": "queued"}
    
    For status check (GET /status?jobId=xxx):
    Returns: {"jobId": "xxx", "status": "processing|completed|failed", "result": {...}, "error": "..."}
    """
    req_id = getattr(context, "aws_request_id", "local")
    
    # Log incoming event
    logger.info(json.dumps({
        "event": "lambda_invoked",
        "request_id": req_id,
        "event_type": type(event).__name__,
        "event_keys": list(event.keys()) if isinstance(event, dict) else "not_dict",
        "has_body": "body" in event if isinstance(event, dict) else False,
        "has_path": "path" in event if isinstance(event, dict) else False,
        "has_queryStringParameters": "queryStringParameters" in event if isinstance(event, dict) else False
    }))
    
    try:
        # Validate OpenAI API key is set
        if not OPENAI_API_KEY:
            logger.error(json.dumps({
                "event": "config_error",
                "request_id": req_id,
                "error": "OPENAI_API_KEY not found in Lambda environment variables"
            }))
            return _err(500, "Configuration error: OPENAI_API_KEY not set", {
                "hint": "Set OPENAI_API_KEY in Lambda environment variables"
            })
        
        # Check if this is an S3 event (from S3 bucket notification)
        if isinstance(event, dict) and "Records" in event:
            records = event.get("Records", [])
            if records and isinstance(records[0], dict) and records[0].get("eventSource") == "aws:s3":
                logger.info(json.dumps({
                    "event": "s3_event_detected",
                    "request_id": req_id,
                    "record_count": len(records)
                }))
                return handle_s3_event(event, context)
        
        # Check if this is an async processing invocation (from Lambda invoke)
        if isinstance(event, dict) and event.get("action") == "process":
            logger.info(json.dumps({
                "event": "async_process_request_detected",
                "request_id": req_id,
                "job_id": event.get("job_id"),
                "video_url": event.get("video_url")
            }))
            
            job_id = event.get("job_id")
            video_url = event.get("video_url")
            extract_visual = event.get("extract_visual", True)
            extract_audio = event.get("extract_audio", True)
            
            if not job_id or not video_url:
                logger.error(json.dumps({
                    "event": "async_process_invalid_payload",
                    "request_id": req_id,
                    "event": event
                }))
                return {
                    "statusCode": 400,
                    "body": json.dumps({"error": "Missing job_id or video_url in async payload"})
                }
            
            # Process the video asynchronously
            process_video_async(job_id, video_url, extract_visual, extract_audio)
            
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Processing started",
                    "job_id": job_id
                })
            }
        
        # Check if this is a status check request
        path = event.get("path", "") if isinstance(event, dict) else ""
        query_params = event.get("queryStringParameters") or {}
        http_method = event.get("httpMethod", "")
        
        # Handle status check endpoint - get all jobs
        if path.endswith("/status"):
            # Get optional status filter from query params
            status_filter = query_params.get("status")  # e.g., ?status=completed
            
            logger.info(json.dumps({
                "event": "get_all_jobs",
                "request_id": req_id,
                "status_filter": status_filter
            }))
            
            all_jobs = get_all_jobs(status_filter=status_filter)
            
            return {
                "statusCode": 200,
                "headers": {
                    "Content-Type": "application/json",
                    "Access-Control-Allow-Origin": "*"
                },
                "body": json.dumps({
                    "jobs": all_jobs,
                    "count": len(all_jobs)
                })
            }
        
        # Handle process request - async mode
        # Parse event - handle API Gateway format
        if isinstance(event, dict) and "body" in event:
            # API Gateway wraps the body in a "body" field
            body_str = event.get("body", "{}")
            if isinstance(body_str, str):
                try:
                    event = json.loads(body_str)
                    logger.info(json.dumps({
                        "event": "parsed_api_gateway_body",
                        "request_id": req_id,
                        "parsed_keys": list(event.keys()) if isinstance(event, dict) else "not_dict"
                    }))
                except json.JSONDecodeError as e:
                    logger.error(json.dumps({
                        "event": "json_parse_error",
                        "request_id": req_id,
                        "error": str(e),
                        "body_preview": body_str[:200] if body_str else "empty"
                    }))
                    return _err(400, "Invalid JSON in request body", {"detail": str(e)})
        elif isinstance(event, str):
            try:
                event = json.loads(event)
                logger.info(json.dumps({
                    "event": "parsed_string_event",
                    "request_id": req_id
                }))
            except json.JSONDecodeError as e:
                logger.error(json.dumps({
                    "event": "json_parse_error",
                    "request_id": req_id,
                    "error": str(e)
                }))
                return _err(400, "Invalid JSON format", {"detail": str(e)})
        
        # Log parsed event structure
        logger.info(json.dumps({
            "event": "event_parsed",
            "request_id": req_id,
            "event_structure": {
                "keys": list(event.keys()) if isinstance(event, dict) else "not_dict",
                "has_link": "link" in event if isinstance(event, dict) else False,
                "has_url": "url" in event if isinstance(event, dict) else False
            }
        }))
        
        # Get video URL
        video_url = None
        if isinstance(event, dict):
            video_url = event.get("link") or event.get("url")
        
        if not video_url:
            logger.error(json.dumps({
                "event": "validation_error",
                "request_id": req_id,
                "error": "Missing 'link' or 'url' parameter",
                "event_keys": list(event.keys()) if isinstance(event, dict) else "not_dict"
            }))
            return _err(400, "Missing 'link' or 'url' parameter", {
                "received_keys": list(event.keys()) if isinstance(event, dict) else "not_dict"
            })
        
        extract_visual = event.get("extract_visual", True) if isinstance(event, dict) else True
        extract_audio = event.get("extract_audio", True) if isinstance(event, dict) else True
        
        # Check if this is an S3 URL and if a job already exists
        job_id = None
        if video_url.startswith("s3://") or "amazonaws.com" in video_url:
            existing_job_id = find_existing_job_by_s3_url(video_url)
            if existing_job_id:
                existing_job = get_job_status(existing_job_id)
                if existing_job:
                    status = existing_job.get('status', 'unknown')
                    logger.info(json.dumps({
                        "event": "api_gateway_existing_job_found",
                        "request_id": req_id,
                        "video_url": video_url,
                        "existing_job_id": existing_job_id,
                        "status": status
                    }))
                    
                    # Return existing job if it's already queued, processing, or completed
                    if status in ['queued', 'processing', 'completed']:
                        return {
                            "statusCode": 202,
                            "body": json.dumps({
                                "jobId": existing_job_id,
                                "status": status,
                                "message": "Job already exists for this video"
                            })
                        }
                    # If failed, allow retry
                    elif status == 'failed':
                        job_id = existing_job_id  # Reuse same job ID for retry
                        logger.info(json.dumps({
                            "event": "api_gateway_retry_failed_job",
                            "request_id": req_id,
                            "video_url": video_url,
                            "job_id": job_id,
                            "reason": "Retrying failed job"
                        }))
        
        # Generate job ID if not already determined
        if not job_id:
            if video_url.startswith("s3://") or "amazonaws.com" in video_url:
                # Use deterministic job ID for S3 URLs
                try:
                    if video_url.startswith("s3://"):
                        parts = video_url.replace("s3://", "").split("/", 1)
                        if len(parts) == 2:
                            bucket, key = parts
                            job_id = generate_job_id_from_s3(bucket, key)
                        else:
                            job_id = str(uuid.uuid4())
                    elif "amazonaws.com" in video_url:
                        parsed = urlparse(video_url)
                        bucket = parsed.netloc.split('.')[0]
                        key = parsed.path.lstrip('/')
                        job_id = generate_job_id_from_s3(bucket, key)
                    else:
                        job_id = str(uuid.uuid4())
                except Exception as e:
                    logger.warning(json.dumps({
                        "event": "deterministic_job_id_failed",
                        "request_id": req_id,
                        "video_url": video_url,
                        "error": str(e),
                        "fallback": "using_uuid"
                    }))
                    job_id = str(uuid.uuid4())
            else:
                # Use UUID for non-S3 URLs (external links)
                job_id = str(uuid.uuid4())
        
        logger.info(json.dumps({
            "event": "job_queued",
            "request_id": req_id,
            "job_id": job_id,
            "url": video_url,
            "extract_visual": extract_visual,
            "extract_audio": extract_audio
        }))
        
        # Save initial job status and invoke Lambda asynchronously
        # This allows us to return immediately while processing continues in a separate invocation
        try:
            # Save initial job status
            save_job_status(job_id, "queued")
            
            # Invoke Lambda asynchronously to process the video
            # Get function name from context
            function_name = context.function_name if context else os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "video-processor")
            
            lambda_client = boto3.client('lambda', region_name=os.environ.get("AWS_REGION", "us-east-1"))
            
            # Prepare payload for async invocation
            async_payload = {
                "action": "process",
                "job_id": job_id,
                "video_url": video_url,
                "extract_visual": extract_visual,
                "extract_audio": extract_audio
            }
            
            logger.info(json.dumps({
                "event": "invoking_async_processing",
                "request_id": req_id,
                "job_id": job_id,
                "function_name": function_name,
                "url": video_url
            }))
            
            # Invoke Lambda asynchronously (InvocationType='Event' returns immediately after queuing)
            response = lambda_client.invoke(
                FunctionName=function_name,
                InvocationType='Event',  # Asynchronous invocation
                Payload=json.dumps(async_payload)
            )
            
            logger.info(json.dumps({
                "event": "async_invocation_triggered",
                "request_id": req_id,
                "job_id": job_id,
                "status_code": response.get("StatusCode"),
                "response_metadata": response.get("ResponseMetadata", {})
            }))
        except Exception as e:
            # Log error and save error status
            logger.error(json.dumps({
                "event": "processing_start_failed",
                "request_id": req_id,
                "job_id": job_id,
                "error": str(e),
                "error_type": type(e).__name__
            }))
            import traceback
            logger.error(f"Processing start traceback: {traceback.format_exc()}")
            
            # Try to save error status
            try:
                save_job_status(job_id, "failed", error=f"Failed to start processing: {str(e)}")
            except:
                pass
        
        # Return 202 Accepted immediately (processing continues in background thread)
        response_body = {
            "jobId": job_id,
            "status": "queued",
            "message": "Video processing started. Use /status endpoint to check progress."
        }
        
        return {
            "statusCode": 202,  # Accepted
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*"
            },
            "body": json.dumps(response_body)
        }
    
    except ValueError as e:
        import traceback
        error_traceback = traceback.format_exc()
        logger.error(json.dumps({
            "event": "validation_error",
            "request_id": req_id,
            "error": str(e),
            "error_type": type(e).__name__,
            "traceback": error_traceback
        }))
        logger.error(f"Validation error traceback: {error_traceback}")
        return _err(400, str(e), {})
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        logger.error(json.dumps({
            "event": "unexpected_error",
            "request_id": req_id,
            "error": str(e),
            "error_type": type(e).__name__,
            "traceback": error_traceback
        }))
        logger.error(f"Unexpected error traceback: {error_traceback}")
        return _err(500, "Internal server error", {"detail": str(e)})


def handle_s3_event(event, context):
    """
    Handler for S3 bucket notification events
    Processes videos automatically when uploaded to S3
    """
    req_id = getattr(context, "aws_request_id", "local")
    
    try:
        records = event.get("Records", [])
        if not records:
            logger.warning(json.dumps({
                "event": "s3_event_no_records",
                "request_id": req_id
            }))
            return {"statusCode": 200, "body": "No records to process"}
        
        # Process each S3 event record
        results = []
        for record in records:
            try:
                # Extract S3 bucket and object key from event
                s3_data = record.get("s3", {})
                bucket_name = s3_data.get("bucket", {}).get("name", "")
                object_key = s3_data.get("object", {}).get("key", "")
                
                # URL decode the key (S3 keys are URL encoded)
                object_key = unquote_plus(object_key)
                
                # Check event name - only process PUT/CREATE events (not DELETE)
                event_name = record.get("eventName", "")
                if not event_name.startswith("ObjectCreated"):
                    logger.info(json.dumps({
                        "event": "s3_event_skipped",
                        "request_id": req_id,
                        "event_name": event_name,
                        "reason": "Not an ObjectCreated event"
                    }))
                    continue
                
                # Filter by file extension (only process video files)
                video_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv', '.wmv', '.m4v']
                if not any(object_key.lower().endswith(ext) for ext in video_extensions):
                    logger.info(json.dumps({
                        "event": "s3_event_skipped",
                        "request_id": req_id,
                        "object_key": object_key,
                        "reason": "Not a video file"
                    }))
                    continue
                
                # Filter by prefix (optional - only process files in uploads/ folder)
                # Remove this check if you want to process all videos
                if not object_key.startswith("uploads/"):
                    logger.info(json.dumps({
                        "event": "s3_event_skipped",
                        "request_id": req_id,
                        "object_key": object_key,
                        "reason": "Not in uploads/ folder"
                    }))
                    continue
                
                # Construct S3 URL
                s3_url = f"s3://{bucket_name}/{object_key}"
                
                logger.info(json.dumps({
                    "event": "s3_event_processing",
                    "request_id": req_id,
                    "bucket": bucket_name,
                    "key": object_key,
                    "s3_url": s3_url,
                    "event_name": event_name
                }))
                
                # Check if job already exists for this S3 object
                existing_job_id = find_existing_job_by_s3_url(s3_url)
                
                if existing_job_id:
                    existing_job = get_job_status(existing_job_id)
                    if existing_job:
                        status = existing_job.get('status', 'unknown')
                        logger.info(json.dumps({
                            "event": "s3_event_skipped_duplicate",
                            "request_id": req_id,
                            "s3_url": s3_url,
                            "existing_job_id": existing_job_id,
                            "existing_status": status,
                            "reason": "Job already exists for this S3 object"
                        }))
                        
                        # Skip processing if job is already queued, processing, or completed
                        if status in ['queued', 'processing', 'completed']:
                            results.append({
                                "jobId": existing_job_id,
                                "s3_url": s3_url,
                                "status": status,
                                "message": "Job already exists for this video"
                            })
                            continue
                        # If failed, allow retry by creating new job
                        elif status == 'failed':
                            logger.info(json.dumps({
                                "event": "s3_event_retry_failed_job",
                                "request_id": req_id,
                                "s3_url": s3_url,
                                "previous_job_id": existing_job_id,
                                "reason": "Previous job failed, creating new job"
                            }))
                            # Fall through to create new job
                
                # Generate deterministic job ID from S3 object
                job_id = generate_job_id_from_s3(bucket_name, object_key)
                
                # Check again with deterministic ID (in case we didn't find it before)
                existing_job = get_job_status(job_id)
                if existing_job:
                    status = existing_job.get('status', 'unknown')
                    if status in ['queued', 'processing', 'completed']:
                        logger.info(json.dumps({
                            "event": "s3_event_skipped_deterministic",
                            "request_id": req_id,
                            "s3_url": s3_url,
                            "job_id": job_id,
                            "status": status,
                            "reason": "Deterministic job ID already exists"
                        }))
                        results.append({
                            "jobId": job_id,
                            "s3_url": s3_url,
                            "status": status,
                            "message": "Job already exists for this video"
                        })
                        continue
                
                # Save initial job status
                save_job_status(job_id, "queued")
                
                # Process video asynchronously (same as API Gateway flow)
                process_video_async(job_id, s3_url, extract_visual=True, extract_audio=True)
                
                results.append({
                    "jobId": job_id,
                    "s3_url": s3_url,
                    "status": "queued"
                })
                
            except Exception as e:
                import traceback
                logger.error(json.dumps({
                    "event": "s3_record_processing_error",
                    "request_id": req_id,
                    "record": record,
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }))
                results.append({
                    "error": str(e),
                    "record": record
                })
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": f"Processed {len(results)} S3 events",
                "results": results
            })
        }
        
    except Exception as e:
        import traceback
        logger.error(json.dumps({
            "event": "s3_event_handler_error",
            "request_id": req_id,
            "error": str(e),
            "traceback": traceback.format_exc()
        }))
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }


# Note: Removed process_handler - no longer using async Lambda invocation
# Processing now happens directly via background threads to avoid duplicate jobs

