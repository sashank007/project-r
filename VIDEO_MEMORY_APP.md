# Video Memory App 📱🎥

A React Native app built with Expo that helps users save and remember content from videos they watch across social media platforms. Users can share video links, get AI-powered summaries and key points, and maintain a personal database of interesting videos.

## 🎯 Purpose

The intent is to solve a common problem: users browse through multiple reels/shorts every day but never remember anything valuable. With this app, you can create a datastore of all videos that are interesting to you, complete with AI-generated summaries and key takeaways.

## ✨ Features

### 1. Link Processing Screen (Home Tab)
- Paste video links from various platforms (YouTube, Instagram, TikTok, Twitter, etc.)
- AI-powered processing that returns:
  - Video title
  - Summary of the content
  - Key points and takeaways
- Clean, modern dark mode UI
- Visual feedback during processing
- Automatic platform detection

### 2. Video Memory Screen (Memory Tab)
- Browse all saved videos in a beautiful card-based layout
- Search functionality across titles, summaries, and key points
- Expandable cards to view full details
- Platform badges to identify video source
- Delete functionality with confirmation
- Empty state guidance

## 🎨 Design

- **Dark Mode First**: The entire app is designed with dark mode as the primary theme
- **Purple Accent**: Modern purple (#6C63FF) accent color for highlights
- **Clean UI**: Rounded corners, proper spacing, and intuitive interactions
- **Haptic Feedback**: Enhanced user experience with tactile responses

## 🏗️ Project Structure

```
project-r/
├── app/
│   ├── (tabs)/
│   │   ├── index.tsx          # Link processing screen
│   │   ├── explore.tsx        # Video memory screen
│   │   └── _layout.tsx        # Tab navigation setup
│   └── _layout.tsx            # Root layout with providers
├── components/                # Reusable UI components
│   ├── themed-text.tsx
│   ├── themed-view.tsx
│   └── ui/
│       └── icon-symbol.tsx
├── constants/
│   └── theme.ts              # Color schemes and fonts
├── contexts/
│   └── VideoContext.tsx      # Global video state management
├── hooks/                    # Custom React hooks
├── services/
│   └── api.ts               # Backend API integration
└── types/
    └── video.ts             # TypeScript interfaces
```

## 🔧 Key Components

### VideoContext
Manages the global state for all videos. Provides:
- `videos`: Array of all saved videos
- `addVideo(url, response, platform)`: Add a new video
- `deleteVideo(id)`: Remove a video
- `clearAllVideos()`: Clear all videos

### APIService
Handles backend communication:
- `processVideoLink(link)`: Send link to backend for processing
- `mockProcessVideoLink(link)`: Simulated API for testing

### Types
```typescript
interface Video {
  id: string;
  title: string;
  platform: string;
  url: string;
  summary: string;
  keyPoints: string[];
  savedAt: string;
}

interface VideoProcessResponse {
  title: string;
  summary: string;
  keyPoints: string[];
}
```

## 🚀 Getting Started

### Prerequisites
- Node.js 18+
- npm or yarn
- Expo CLI
- iOS Simulator or Android Emulator (or Expo Go app)

### Installation

1. Install dependencies:
```bash
npm install
```

2. Start the development server:
```bash
npm start
```

3. Run on your preferred platform:
```bash
npm run android  # For Android
npm run ios      # For iOS
npm run web      # For Web
```

## 🔌 Backend Integration

### Current State
The app currently uses a mock API (`APIService.mockProcessVideoLink`) that simulates the backend response with sample data.

### Integrating Your Backend

1. **Update the API URL** in `services/api.ts`:
```typescript
const API_BASE_URL = 'https://your-backend-url.com/api';
```

2. **Switch to Real API** in `app/(tabs)/index.tsx`:
```typescript
// Change from:
const processedData = await APIService.mockProcessVideoLink(link);

// To:
const processedData = await APIService.processVideoLink(link);
```

3. **Expected Backend Response Format**:
```json
{
  "title": "Video Title Here",
  "summary": "A comprehensive summary of the video content...",
  "keyPoints": [
    "First key takeaway",
    "Second important point",
    "Third main concept"
  ]
}
```

4. **Backend Endpoint**:
- **URL**: `POST /api/process`
- **Body**: `{ "link": "https://..." }`
- **Headers**: `Content-Type: application/json`

### Adding Authentication
If your backend requires authentication, update the API service:
```typescript
headers: {
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${yourAuthToken}`,
}
```

## 💾 Data Persistence

Currently, video data is stored in memory using React Context. For production:

### Option 1: AsyncStorage (Local)
```bash
npm install @react-native-async-storage/async-storage
```

Update `contexts/VideoContext.tsx` to persist to AsyncStorage.

### Option 2: Backend Storage
Modify `VideoContext` to sync with your backend:
- Send saved videos to backend
- Fetch user's videos on app load
- Sync deletions with backend

### Option 3: SQLite (Local Database)
```bash
npm install expo-sqlite
```

For larger datasets and complex queries.

## 🎯 Supported Platforms

The app automatically detects links from:
- ✅ YouTube
- ✅ Instagram Reels
- ✅ TikTok
- ✅ Twitter/X
- ✅ Other video platforms

Detection is handled in the `detectPlatform()` function in `app/(tabs)/index.tsx`.

## 📱 Features to Add

Here are some potential enhancements:

1. **Categories/Tags**: Organize videos by topic
2. **Favorites**: Mark important videos
3. **Share**: Share summaries with friends
4. **Export**: Export summaries as PDF or notes
5. **Voice Notes**: Add personal thoughts to videos
6. **Collections**: Create themed collections
7. **Reminders**: Set reminders to review videos
8. **Stats**: View usage statistics
9. **Offline Mode**: Cache videos for offline viewing
10. **Deep Linking**: Handle shared links from other apps

## 🎨 Customization

### Changing Colors
Edit `constants/theme.ts`:
```typescript
const tintColorDark = '#6C63FF'; // Change accent color
background: '#0A0A0F',           // Change background
```

### Adding New Platforms
Update `detectPlatform()` and `getPlatformIcon()` functions to support more video platforms.

### Modifying Card Layout
The video card component is in `app/(tabs)/explore.tsx` in the `renderVideoCard` function.

## 🐛 Troubleshooting

### Videos not saving
- Check VideoContext is properly wrapped around the app
- Verify `addVideo()` is being called after processing

### Dark mode not working
- The app forces dark mode in `app/_layout.tsx`
- Check `colorScheme` is set to `'dark'`

### API errors
- Verify backend URL is correct
- Check network connectivity
- Review backend response format

## 📄 License

This project is part of project-r and follows its licensing terms.

## 🤝 Contributing

This is a personal project, but suggestions are welcome!

---

**Built with ❤️ using Expo and React Native**

