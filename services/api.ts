import { VideoProcessResponse } from '@/types/video';

const API_BASE_URL = 'https://31awa9l9ba.execute-api.us-east-1.amazonaws.com/Prod';

export interface JobStatus {
  jobId: string;
  status: 'queued' | 'processing' | 'completed' | 'failed';
  createdAt?: string;
  updatedAt?: string;
  result?: VideoProcessResponse;
  error?: string;
}

export interface AllJobsResponse {
  jobs: JobStatus[];
  count: number;
}

export class APIService {
  /**
   * Submit a video for async processing
   * @param link - The video URL to process (can be external URL or S3 URL)
   * @returns Promise with job ID
   */
  static async submitVideoForProcessing(link: string): Promise<{ jobId: string; status: string }> {
    try {
      // Use AbortController for timeout (5 seconds max)
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 5000);
      
      const response = await fetch(`${API_BASE_URL}/process`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ link }),
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      
      // Check if async response (has jobId)
      if (data.jobId) {
        return {
          jobId: data.jobId,
          status: data.status || 'queued',
        };
      }
      
      // Legacy synchronous response (for backward compatibility)
      if (data.title && data.summary) {
        // If we get a direct result, return it wrapped
        throw new Error('Unexpected synchronous response format');
      }

      throw new Error('Invalid response format from server');
    } catch (error) {
      console.error('Error submitting video for processing:', error);
      throw error;
    }
  }

  /**
   * Get all jobs from DynamoDB, optionally filtered by status
   * @param statusFilter - Optional status filter ('completed', 'processing', 'failed', 'queued')
   * @returns Promise with all jobs
   */
  static async getAllJobs(statusFilter?: 'queued' | 'processing' | 'completed' | 'failed'): Promise<AllJobsResponse> {
    try {
      let url = `${API_BASE_URL}/status`;
      if (statusFilter) {
        url += `?status=${encodeURIComponent(statusFilter)}`;
      }
      console.log('Getting all jobs:', url);

      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        const errorText = await response.text();
        console.error('Get all jobs failed:', response.status, errorText);
        throw new Error(`HTTP error! status: ${response.status} - ${errorText}`);
      }

      // Parse JSON response
      let data: AllJobsResponse;
      try {
        const text = await response.text();
        if (!text) {
          throw new Error('Empty response from server');
        }
        data = JSON.parse(text);
      } catch (parseError) {
        console.error('Failed to parse jobs response:', parseError);
        throw new Error('Invalid JSON response from server');
      }

      // Validate response structure
      if (!data.jobs || !Array.isArray(data.jobs)) {
        console.error('Invalid jobs response structure:', data);
        throw new Error('Invalid jobs response format');
      }

      return data;
    } catch (error) {
      console.error('Error getting all jobs:', error);
      // Re-throw with more context
      if (error instanceof Error) {
        throw error;
      }
      throw new Error(`Unknown error getting all jobs: ${String(error)}`);
    }
  }

  /**
   * Get a specific job by ID (for backward compatibility)
   * @param jobId - The job ID to check
   * @returns Promise with job status
   */
  static async getJobStatus(jobId: string): Promise<JobStatus> {
    try {
      const allJobs = await this.getAllJobs();
      const job = allJobs.jobs.find(j => j.jobId === jobId);
      
      if (!job) {
        throw new Error('Job not found');
      }
      
      return job;
    } catch (error) {
      console.error('Error checking job status:', error);
      if (error instanceof Error) {
        throw error;
      }
      throw new Error(`Unknown error checking job status: ${String(error)}`);
    }
  }

  /**
   * Poll job status until completion or failure
   * @param jobId - The job ID to poll
   * @param onProgress - Optional callback for status updates
   * @param maxAttempts - Maximum polling attempts (default: 60)
   * @param pollInterval - Polling interval in ms (default: 2000)
   * @returns Promise with the final result
   */
  static async pollJobStatus(
    jobId: string,
    onProgress?: (status: JobStatus) => void,
    maxAttempts: number = 60,
    pollInterval: number = 2000
  ): Promise<VideoProcessResponse> {
    let attempts = 0;

    if (!jobId || jobId.trim() === '') {
      throw new Error('Job ID is required for polling');
    }

    while (attempts < maxAttempts) {
      try {
        const status = await this.getJobStatus(jobId);
        
        if (onProgress) {
          try {
            onProgress(status);
          } catch (progressError) {
            console.error('Error in progress callback:', progressError);
            // Continue polling even if callback fails
          }
        }

        if (status.status === 'completed') {
          if (status.result) {
            return status.result;
          } else {
            throw new Error('Job completed but result is missing');
          }
        }

        if (status.status === 'failed') {
          throw new Error(status.error || 'Job processing failed');
        }

        // Wait before next poll (only if not completed/failed)
        await new Promise(resolve => setTimeout(resolve, pollInterval));
        attempts++;
      } catch (error) {
        // If it's a "Job not found" error, wait a bit and retry (might be eventual consistency)
        if (error instanceof Error && error.message === 'Job not found' && attempts < 3) {
          console.log('Job not found yet, retrying...');
          await new Promise(resolve => setTimeout(resolve, pollInterval));
          attempts++;
          continue;
        }
        // Re-throw other errors
        throw error;
      }
    }

    throw new Error(`Job polling timeout after ${maxAttempts} attempts - processing took too long`);
  }

  /**
   * Process a video link (async) and wait for completion
   * @param link - The video URL to process
   * @param onProgress - Optional callback for status updates
   * @returns Promise with the processed video data
   */
  static async processVideoLink(
    link: string,
    onProgress?: (status: JobStatus) => void
  ): Promise<VideoProcessResponse> {
    // Submit for processing
    const { jobId } = await this.submitVideoForProcessing(link);
    
    // Poll for results
    return this.pollJobStatus(jobId, onProgress);
  }

  /**
   * Process a video file by uploading to S3 and then processing
   * @param s3Url - The S3 URL of the uploaded video
   * @param onProgress - Optional callback for status updates
   * @returns Promise with the processed video data
   */
  static async processVideoFile(
    s3Url: string,
    onProgress?: (status: JobStatus) => void
  ): Promise<VideoProcessResponse> {
    return this.processVideoLink(s3Url, onProgress);
  }

  /**
   * Simulated API call for testing purposes
   * This can be used while the backend is being developed
   */
  static async mockProcessVideoLink(link: string): Promise<VideoProcessResponse> {
    // Simulate network delay
    await new Promise(resolve => setTimeout(resolve, 2000));

    return {
      title: 'Sample Video Title',
      summary: 'This is a sample summary of the video content. The backend will provide actual summaries based on the video analysis.',
      keyPoints: [
        'First key takeaway from the video',
        'Second important point discussed',
        'Third main concept covered',
        'Fourth notable insight shared',
      ],
      orientation: 'horizontal',
      isScreenRecording: false,
    };
  }

  /**
   * Mock process video file (for testing)
   */
  static async mockProcessVideoFile(s3Url: string): Promise<VideoProcessResponse> {
    return this.mockProcessVideoLink(s3Url);
  }
}

