import React, { createContext, useContext, useState, useCallback } from 'react';
import { Video, VideoProcessResponse } from '@/types/video';
import { APIService } from '@/services/api';

interface VideoContextType {
  videos: Video[];
  addVideo: (url: string, response: VideoProcessResponse, platform: string) => void;
  deleteVideo: (id: string) => void;
  clearAllVideos: () => void;
  loadVideosFromDynamoDB: () => Promise<void>;
}

const VideoContext = createContext<VideoContextType | undefined>(undefined);

// Mock data for initial testing
const INITIAL_VIDEOS: Video[] = [
  {
    id: '1',
    title: 'How to Build Better Habits',
    platform: 'YouTube',
    url: 'https://youtube.com/watch?v=example1',
    summary: 'A comprehensive guide on building sustainable habits through small, incremental changes and maintaining consistency over time.',
    keyPoints: [
      'Start with tiny habits that take less than 2 minutes',
      'Stack new habits onto existing ones',
      'Track your progress daily for motivation',
      'Focus on identity-based habits rather than outcome-based',
    ],
    savedAt: '2024-01-15',
  },
  {
    id: '2',
    title: 'The Future of AI in 2024',
    platform: 'Instagram',
    url: 'https://instagram.com/reel/example2',
    summary: 'Exploring the latest developments in artificial intelligence and how they will shape our daily lives in the coming year.',
    keyPoints: [
      'AI will become more integrated into everyday apps',
      'Ethical considerations are becoming paramount',
      'Open-source AI models are gaining traction',
    ],
    savedAt: '2024-01-14',
  },
  {
    id: '3',
    title: 'Productivity Tips from Top CEOs',
    platform: 'TikTok',
    url: 'https://tiktok.com/@user/video/example3',
    summary: 'Learn the daily routines and productivity hacks that successful CEOs use to maximize their efficiency and maintain work-life balance.',
    keyPoints: [
      'Wake up early and exercise consistently',
      'Time-block your calendar for deep work',
      'Delegate tasks that others can do 80% as well',
      'Schedule regular breaks to prevent burnout',
    ],
    savedAt: '2024-01-13',
  },
];

export function VideoProvider({ children }: { children: React.ReactNode }) {
  const [videos, setVideos] = useState<Video[]>(INITIAL_VIDEOS);

  const addVideo = useCallback((url: string, response: VideoProcessResponse, platform: string) => {
    console.log('[VideoContext] Adding video with thumbnails:', {
      thumbnailsCount: response.thumbnails?.length || 0,
      thumbnails: response.thumbnails || []
    });
    
    const newVideo: Video = {
      id: Date.now().toString(),
      url,
      platform,
      title: response.title,
      summary: response.summary,
      keyPoints: response.keyPoints,
      tags: response.tags || [], // Save tags from AI analysis
      products: response.products || [], // Save products from AI analysis
      recipe: response.recipe, // Save recipe from AI analysis
      savedAt: new Date().toISOString().split('T')[0],
      orientation: response.orientation,
      isScreenRecording: response.isScreenRecording,
      uploadType: url.startsWith('s3://') || url.includes('amazonaws.com') ? 'file' : 'url',
      thumbnails: response.thumbnails, // Save thumbnails from AI-selected key frames
    };
    
    console.log('[VideoContext] Saved video thumbnails:', newVideo.thumbnails?.length || 0);
    
    setVideos(prev => [newVideo, ...prev]);
  }, []);

  const deleteVideo = useCallback((id: string) => {
    setVideos(prev => prev.filter(video => video.id !== id));
  }, []);

  const clearAllVideos = useCallback(() => {
    setVideos([]);
  }, []);

  const loadVideosFromDynamoDB = useCallback(async () => {
    try {
      // Get all completed jobs from DynamoDB
      const response = await APIService.getAllJobs('completed');
      
      // Convert jobs to Video format
      const loadedVideos: Video[] = response.jobs
        .filter(job => job.result) // Only include jobs with results
        .map(job => {
          const result = job.result!;
          
          // Debug logging for products
          if (result.products) {
            console.log(`[VideoContext] Job ${job.jobId} has products:`, result.products);
            console.log(`[VideoContext] Products type:`, typeof result.products, Array.isArray(result.products));
          }
          
          return {
            id: job.jobId,
            url: result.thumbnails?.[0] || '', // Use thumbnail URL or empty
            platform: 'S3', // Default platform
            title: result.title || 'Untitled Video',
            summary: result.summary || '',
            keyPoints: result.keyPoints || [],
            tags: result.tags || [], // Load tags from DynamoDB
            products: Array.isArray(result.products) ? result.products : (result.products ? [result.products] : []), // Ensure products is an array
            recipe: result.recipe, // Load recipe from DynamoDB
            savedAt: job.createdAt ? new Date(job.createdAt).toISOString().split('T')[0] : new Date().toISOString().split('T')[0],
            orientation: result.orientation,
            isScreenRecording: result.isScreenRecording,
            uploadType: 'file',
            thumbnails: result.thumbnails || []
          };
        });
      
      // Replace videos with loaded ones (or merge if you want to keep local ones)
      setVideos(loadedVideos);
      
      console.log(`[VideoContext] Loaded ${loadedVideos.length} videos from DynamoDB`);
    } catch (error) {
      console.error('[VideoContext] Failed to load videos from DynamoDB:', error);
      throw error;
    }
  }, []);

  return (
    <VideoContext.Provider value={{ videos, addVideo, deleteVideo, clearAllVideos, loadVideosFromDynamoDB }}>
      {children}
    </VideoContext.Provider>
  );
}

export function useVideos() {
  const context = useContext(VideoContext);
  if (context === undefined) {
    throw new Error('useVideos must be used within a VideoProvider');
  }
  return context;
}

