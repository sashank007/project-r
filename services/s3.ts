/**
 * S3 Upload Service
 * Handles uploading video files to S3 and getting presigned URLs
 */

const API_BASE_URL = 'https://vmynvd9gkl.execute-api.us-east-1.amazonaws.com/Prod';

export interface UploadProgress {
  loaded: number;
  total: number;
  percentage: number;
}

export interface S3UploadResult {
  s3Url: string;
  key: string;
  bucket: string;
}

export class S3Service {
  /**
   * Get a presigned URL for uploading to S3
   * This should be called from your backend API
   */
  static async getPresignedUploadUrl(filename: string, contentType: string): Promise<{ uploadUrl: string; s3Url: string }> {
    try {
      const response = await fetch(`${API_BASE_URL}/upload-url`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          filename,
          contentType,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      return {
        uploadUrl: data.uploadUrl,
        s3Url: data.s3Url,
      };
    } catch (error) {
      console.error('Error getting presigned URL:', error);
      throw error;
    }
  }

  /**
   * Upload file to S3 using presigned URL
   */
  static async uploadToS3(
    fileUri: string,
    presignedUrl: string,
    contentType: string,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<void> {
    try {
      // For React Native, we need to convert file URI to blob/form data
      const response = await fetch(fileUri);
      const blob = await response.blob();

      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener('progress', (event) => {
          if (event.lengthComputable && onProgress) {
            onProgress({
              loaded: event.loaded,
              total: event.total,
              percentage: (event.loaded / event.total) * 100,
            });
          }
        });

        xhr.addEventListener('load', () => {
          if (xhr.status === 200) {
            resolve();
          } else {
            reject(new Error(`Upload failed with status ${xhr.status}`));
          }
        });

        xhr.addEventListener('error', () => {
          reject(new Error('Upload failed'));
        });

        xhr.open('PUT', presignedUrl);
        xhr.setRequestHeader('Content-Type', contentType);
        xhr.send(blob);
      });
    } catch (error) {
      console.error('Error uploading to S3:', error);
      throw error;
    }
  }

  /**
   * Complete upload flow: get presigned URL and upload file
   * Supports both videos and images
   */
  static async uploadVideoFile(
    fileUri: string,
    filename: string,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<S3UploadResult> {
    try {
      // Determine content type based on file extension
      const extension = filename.split('.').pop()?.toLowerCase() || '';
      let contentType = 'video/mp4'; // Default
      
      if (extension.match(/^(jpg|jpeg|png|gif|webp|heic)$/)) {
        contentType = `image/${extension === 'jpg' ? 'jpeg' : extension}`;
      } else if (extension.match(/^(mp4|mov|avi|mkv|webm)$/)) {
        contentType = `video/${extension === 'mov' ? 'quicktime' : extension}`;
      }
      
      // Get presigned URL
      const { uploadUrl, s3Url } = await this.getPresignedUploadUrl(filename, contentType);
      
      // Upload file
      await this.uploadToS3(fileUri, uploadUrl, contentType, onProgress);
      
      // Parse S3 URL to get bucket and key
      const url = new URL(s3Url);
      const bucket = url.hostname.split('.')[0];
      const key = url.pathname.substring(1);
      
      return {
        s3Url,
        key,
        bucket,
      };
    } catch (error) {
      console.error('Error in upload flow:', error);
      throw error;
    }
  }

  /**
   * Mock upload for testing (simulates upload without actual S3)
   */
  static async mockUploadVideoFile(
    fileUri: string,
    filename: string,
    onProgress?: (progress: UploadProgress) => void
  ): Promise<S3UploadResult> {
    // Simulate upload progress
    if (onProgress) {
      for (let i = 0; i <= 100; i += 10) {
        await new Promise(resolve => setTimeout(resolve, 100));
        onProgress({
          loaded: i,
          total: 100,
          percentage: i,
        });
      }
    }

    // Return mock S3 URL
    return {
      s3Url: `s3://mock-bucket/uploads/${Date.now()}-${filename}`,
      key: `uploads/${Date.now()}-${filename}`,
      bucket: 'mock-bucket',
    };
  }
}

