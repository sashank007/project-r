export interface Product {
  name: string;
  description: string;
  url: string;
  category: string;
}

export interface RecipeIngredient {
  name: string;
  amount?: string;
  unit?: string;
  notes?: string;
}

export interface RecipeStep {
  stepNumber: number;
  instruction: string;
  duration?: string;
  temperature?: string;
}

export interface Recipe {
  recipeName: string;
  description: string;
  servings?: number;
  prepTime?: string;
  cookTime?: string;
  totalTime?: string;
  difficulty?: 'easy' | 'medium' | 'hard';
  cuisine?: string;
  ingredients: RecipeIngredient[];
  instructions: RecipeStep[];
  tips?: string[];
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
  recipe?: Recipe; // Recipe extracted from food-related videos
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
  recipe?: Recipe; // Recipe extracted from food-related videos
  orientation?: 'vertical' | 'horizontal';
  isScreenRecording?: boolean;
  thumbnails?: string[]; // S3 URLs for thumbnail images
}

