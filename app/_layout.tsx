import { DarkTheme, DefaultTheme, ThemeProvider } from '@react-navigation/native';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import 'react-native-reanimated';

import { useColorScheme } from '@/hooks/use-color-scheme';
import { VideoProvider } from '@/contexts/VideoContext';

export const unstable_settings = {
  anchor: '(tabs)',
};

export default function RootLayout() {
  // Force dark mode for this app
  const colorScheme = 'dark';

  return (
    <VideoProvider>
      <ThemeProvider value={DarkTheme}>
        <Stack>
          <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
          <Stack.Screen name="modal" options={{ presentation: 'modal', title: 'Modal' }} />
        </Stack>
        <StatusBar style="light" />
      </ThemeProvider>
    </VideoProvider>
  );
}
