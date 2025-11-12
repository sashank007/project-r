# Quick Start Guide 🚀

Get your Video Memory App up and running in minutes!

## 📱 What You Just Got

A fully functional dark-mode React Native app with:
- **Screen 1**: Link processing - paste video links and get AI summaries
- **Screen 2**: Video memory - browse and search all your saved videos

## 🏃‍♂️ Run the App Now

```bash
# Install dependencies (if not already done)
npm install

# Start the app
npm start

# Then press:
# 'a' for Android
# 'i' for iOS
# 'w' for Web
```

## 🎯 Try It Out

1. **Open the app** - You'll see the "Process" tab (link processing screen)
2. **Paste any link** - Try: `https://youtube.com/watch?v=test`
3. **Tap "Process Link"** - Watch it simulate processing (2 second delay)
4. **View the result** - See the summary and key points appear
5. **Switch to "Memory" tab** - See your saved video plus 3 demo videos
6. **Search videos** - Type in the search box to filter
7. **Tap a video card** - Expand to see full details
8. **Delete a video** - Tap the trash icon to remove it

## 🎨 Current State

### ✅ Fully Implemented
- Dark mode UI with purple accents
- Link processing screen with input and results
- Video memory screen with search
- Expandable video cards
- Delete functionality
- Platform detection (YouTube, Instagram, TikTok, Twitter)
- Mock API (simulates backend responses)
- Global state management (VideoContext)
- TypeScript types

### 🔜 Ready for Backend Integration
The app is **ready** to connect to your backend. You just need to:
1. Build the backend (see `BACKEND_SPEC.md`)
2. Update the API URL in `services/api.ts`
3. Switch one line in `app/(tabs)/index.tsx`

## 📁 Key Files

| File | Purpose |
|------|---------|
| `app/(tabs)/index.tsx` | Link processing screen |
| `app/(tabs)/explore.tsx` | Video memory screen |
| `contexts/VideoContext.tsx` | Video state management |
| `services/api.ts` | Backend API integration |
| `types/video.ts` | TypeScript interfaces |
| `constants/theme.ts` | Colors and styling |

## 🔧 Customization

### Change Accent Color
Edit `constants/theme.ts`:
```typescript
const tintColorDark = '#6C63FF'; // Change this to any color
```

### Add More Platforms
In `app/(tabs)/index.tsx`, update `detectPlatform()`:
```typescript
if (url.includes('vimeo.com')) return 'Vimeo';
```

And in `app/(tabs)/explore.tsx`, update `getPlatformIcon()`:
```typescript
case 'vimeo':
  return 'play.circle.fill';
```

## 🎯 Next Steps

### 1. Test the UI
- Try all features
- Check on different screen sizes
- Test edge cases (empty states, long text, etc.)

### 2. Build Backend
- Follow `BACKEND_SPEC.md`
- Implement the `/api/process` endpoint
- Test with real video URLs

### 3. Connect Backend
- Update API URL in `services/api.ts`
- Switch from mock to real API
- Test end-to-end flow

### 4. Add Persistence (Optional)
Choose one:
- **AsyncStorage**: Local storage, simple
- **Backend Storage**: Cloud-based, syncs across devices
- **SQLite**: Local database, good for complex queries

### 5. Deploy
- Build the app: `npm run build`
- Submit to App Store / Play Store

## 📚 Documentation

- **Full Documentation**: See `VIDEO_MEMORY_APP.md`
- **Backend Spec**: See `BACKEND_SPEC.md`
- **Expo Docs**: https://docs.expo.dev

## 🆘 Common Issues

### App won't start
```bash
# Clear cache and reinstall
rm -rf node_modules
npm install
npm start -- --clear
```

### Dark mode not showing
- Already forced in `app/_layout.tsx`
- Should work automatically

### Videos not saving
- Check that you're on the Memory tab after processing
- Videos are in memory only (cleared on app restart)

## 💡 Tips

1. **Test with Mock Data**: The app comes with 3 sample videos to test the memory screen
2. **Platform Icons**: Uses iOS SF Symbols via IconSymbol component
3. **Search is Smart**: Searches titles, summaries, AND key points
4. **Delete is Safe**: Always shows confirmation before deleting

## 🎉 You're All Set!

Your Video Memory App is ready to go. Start the dev server and enjoy!

```bash
npm start
```

Happy coding! 🚀

