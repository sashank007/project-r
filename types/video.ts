export interface Product {
  name: string;
  description: string;
  url: string;
  category: string;
}

export interface Video {
  id: string;
  title: string;
  platform: string;
  url: string;
  summary: string;
  keyPoints: string[];
  tags?: string[]; // Tags for searching and categorization
  products?: Product[]; // Products/items found in the video with links
  savedAt: string;
  orientation?: 'vertical' | 'horizontal';
  isScreenRecording?: boolean;
  uploadType?: 'url' | 'file';
  thumbnails?: string[]; // S3 URLs for thumbnail images
}

export interface VideoProcessResponse {
  title: string;
  summary: string;
  keyPoints: string[];
  tags?: string[]; // Tags for searching and categorization
  products?: Product[]; // Products/items found in the video with links
  orientation?: 'vertical' | 'horizontal';
  isScreenRecording?: boolean;
  thumbnails?: string[]; // S3 URLs for thumbnail images
}

