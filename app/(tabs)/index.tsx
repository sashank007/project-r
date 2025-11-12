import { useState } from 'react';
import { StyleSheet, TextInput, TouchableOpacity, ScrollView, ActivityIndicator, Alert, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { IconSymbol } from '@/components/ui/icon-symbol';
import { useColorScheme } from '@/hooks/use-color-scheme';
import { Colors } from '@/constants/theme';
import { useVideos } from '@/contexts/VideoContext';
import { VideoProcessResponse } from '@/types/video';
import { APIService } from '@/services/api';
import { S3Service } from '@/services/s3';
import { TagList } from '@/components/tag';

type UploadMode = 'file' | 'link';

interface SelectedFile {
  canceled: boolean;
  assets: Array<{
    uri: string;
    name: string;
    size: number;
    mimeType: string;
  }>;
}

export default function LinkProcessingScreen() {
  const colorScheme = useColorScheme();
  const { addVideo } = useVideos();
  const [mode, setMode] = useState<UploadMode>('file');
  const [link, setLink] = useState('');
  const [selectedFile, setSelectedFile] = useState<SelectedFile | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [processingStatus, setProcessingStatus] = useState<string>('');
  const [result, setResult] = useState<VideoProcessResponse | null>(null);

  const detectPlatform = (url: string): string => {
    if (url.includes('youtube.com') || url.includes('youtu.be')) return 'YouTube';
    if (url.includes('instagram.com')) return 'Instagram';
    if (url.includes('tiktok.com')) return 'TikTok';
    if (url.includes('twitter.com') || url.includes('x.com')) return 'Twitter';
    if (url.startsWith('s3://') || url.includes('amazonaws.com')) return 'S3';
    return 'File Upload';
  };

  const pickVideoFile = async () => {
    try {
      // Use ImagePicker for better gallery access (especially for photos)
      const { status } = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (status !== 'granted') {
        Alert.alert('Permission Denied', 'Gallery permission is required');
        return;
      }

      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ImagePicker.MediaTypeOptions.All,
        allowsEditing: false,
        quality: 1,
        allowsMultipleSelection: false,
      });

      if (!result.canceled && result.assets[0]) {
        const asset = result.assets[0];
        const isVideo = asset.type === 'video';
        const extension = isVideo ? 'mp4' : (asset.uri.split('.').pop() || 'jpg');
        const mimeType = isVideo ? 'video/mp4' : `image/${extension}`;
        
        setSelectedFile({
          canceled: false,
          assets: [{
            uri: asset.uri,
            name: asset.fileName || `${isVideo ? 'video' : 'image'}_${Date.now()}.${extension}`,
            size: asset.fileSize || 0,
            mimeType: mimeType,
          }],
        });
        setLink('');
      }
    } catch (error) {
      Alert.alert('Error', 'Failed to pick file');
      console.error(error);
    }
  };

  const pickVideoFromCamera = async () => {
    try {
      const { status } = await ImagePicker.requestCameraPermissionsAsync();
      if (status !== 'granted') {
        Alert.alert('Permission Denied', 'Camera permission is required');
        return;
      }

      const result = await ImagePicker.launchCameraAsync({
        mediaTypes: ImagePicker.MediaTypeOptions.All,
        allowsEditing: true,
        quality: 1,
      });

      if (!result.canceled && result.assets[0]) {
        const asset = result.assets[0];
        const isVideo = asset.type === 'video';
        const extension = isVideo ? 'mp4' : (asset.uri.split('.').pop() || 'jpg');
        const mimeType = isVideo ? 'video/mp4' : `image/${extension}`;
        
        // Convert ImagePicker result to DocumentPicker-like format
        setSelectedFile({
          canceled: false,
          assets: [{
            uri: asset.uri,
            name: `${isVideo ? 'video' : 'image'}_${Date.now()}.${extension}`,
            size: asset.fileSize || 0,
            mimeType: mimeType,
          }],
        });
        setLink('');
      }
    } catch (error) {
      Alert.alert('Error', 'Failed to capture media');
      console.error(error);
    }
  };

  const processFile = async () => {
    if (!selectedFile || selectedFile.canceled || !selectedFile.assets[0]) {
      Alert.alert('Error', 'Please select a file');
      return;
    }

    setIsProcessing(true);
    setIsUploading(true);
    setResult(null);
    setUploadProgress(0);

    try {
      const file = selectedFile.assets[0];
      const isImage = file.mimeType?.startsWith('image/');
      const defaultExtension = isImage ? 'jpg' : 'mp4';
      const filename = file.name || `${isImage ? 'image' : 'video'}_${Date.now()}.${defaultExtension}`;

      // Upload to S3
      const uploadResult = await S3Service.uploadVideoFile(
        file.uri,
        filename,
        (progress) => {
          setUploadProgress(progress.percentage);
        }
      );

      setIsUploading(false);

      // Submit for processing (async - don't wait)
      setProcessingStatus('Submitting...');
      const { jobId } = await APIService.submitVideoForProcessing(uploadResult.s3Url);
      
      setProcessingStatus('');
      setIsProcessing(false);
      setIsUploading(false);
      
      Alert.alert(
        'Submitted!', 
        'Your video is being processed. Check the Memory tab in a few moments to see the results.',
        [{ text: 'OK', onPress: () => {
          setSelectedFile(null);
          setUploadProgress(0);
          setLink('');
        }}]
      );
    } catch (error) {
      Alert.alert('Error', 'Failed to process the file. Please try again.');
      console.error(error);
      setProcessingStatus('');
    } finally {
      setIsProcessing(false);
      setIsUploading(false);
    }
  };

  const processLink = async () => {
    if (!link.trim()) {
      Alert.alert('Error', 'Please enter a valid link');
      return;
    }

    setIsProcessing(true);
    setResult(null);
    setProcessingStatus('Submitting...');

    try {
      // Submit for processing (async - don't wait)
      const { jobId } = await APIService.submitVideoForProcessing(link);
      
      setProcessingStatus('');
      setIsProcessing(false);
      
      Alert.alert(
        'Submitted!', 
        'Your video is being processed. Check the Memory tab in a few moments to see the results.',
        [{ text: 'OK', onPress: () => {
          setLink('');
        }}]
      );
      
    } catch (error) {
      Alert.alert('Error', 'Failed to process the link. Please try again.');
      console.error(error);
      setProcessingStatus('');
    } finally {
      setIsProcessing(false);
    }
  };

  const clearInput = () => {
    if (mode === 'file') {
      setSelectedFile(null);
    } else {
      setLink('');
    }
    setResult(null);
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <ThemedView style={styles.container}>
      <ScrollView 
        style={styles.scrollView}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <ThemedView style={styles.header}>
          <IconSymbol 
            name={mode === 'file' ? "video.fill" : "link.circle.fill"} 
            size={60} 
            color={Colors[colorScheme ?? 'dark'].tint}
          />
          <ThemedText type="title" style={styles.title}>
            Save Your Videos
          </ThemedText>
          <ThemedText style={styles.subtitle}>
            {mode === 'file' 
              ? 'Upload a video or image to get AI-powered insights'
              : 'Paste a video link to get AI-powered insights'}
          </ThemedText>
        </ThemedView>

        {/* Mode Toggle */}
        <ThemedView style={styles.modeToggle}>
          <TouchableOpacity
            style={[
              styles.modeButton,
              mode === 'file' && styles.modeButtonActive,
              { borderColor: Colors[colorScheme ?? 'dark'].icon }
            ]}
            onPress={() => {
              setMode('file');
              setLink('');
              setResult(null);
            }}
          >
            <IconSymbol 
              name="video.fill" 
              size={20} 
              color={mode === 'file' ? Colors[colorScheme ?? 'dark'].tint : Colors[colorScheme ?? 'dark'].icon}
            />
            <ThemedText style={[
              styles.modeButtonText,
              mode === 'file' && { color: Colors[colorScheme ?? 'dark'].tint }
            ]}>
              Upload File
            </ThemedText>
          </TouchableOpacity>
          <TouchableOpacity
            style={[
              styles.modeButton,
              mode === 'link' && styles.modeButtonActive,
              { borderColor: Colors[colorScheme ?? 'dark'].icon }
            ]}
            onPress={() => {
              setMode('link');
              setSelectedFile(null);
              setResult(null);
            }}
          >
            <IconSymbol 
              name="link.circle.fill" 
              size={20} 
              color={mode === 'link' ? Colors[colorScheme ?? 'dark'].tint : Colors[colorScheme ?? 'dark'].icon}
            />
            <ThemedText style={[
              styles.modeButtonText,
              mode === 'link' && { color: Colors[colorScheme ?? 'dark'].tint }
            ]}>
              Paste Link
            </ThemedText>
          </TouchableOpacity>
        </ThemedView>

        <ThemedView style={styles.inputSection}>
          {mode === 'file' ? (
            <>
              {!selectedFile || selectedFile.canceled ? (
                <ThemedView style={styles.filePickerContainer}>
                  <TouchableOpacity
                    style={[
                      styles.filePickerButton,
                      { borderColor: Colors[colorScheme ?? 'dark'].icon }
                    ]}
                    onPress={pickVideoFile}
                  >
                    <IconSymbol name="folder.fill" size={32} color={Colors[colorScheme ?? 'dark'].tint} />
                    <ThemedText style={styles.filePickerText}>Choose from Gallery</ThemedText>
                    <ThemedText style={styles.filePickerSubtext}>Videos & Photos</ThemedText>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={[
                      styles.filePickerButton,
                      { borderColor: Colors[colorScheme ?? 'dark'].icon }
                    ]}
                    onPress={pickVideoFromCamera}
                  >
                    <IconSymbol name="camera.fill" size={32} color={Colors[colorScheme ?? 'dark'].tint} />
                    <ThemedText style={styles.filePickerText}>Camera</ThemedText>
                    <ThemedText style={styles.filePickerSubtext}>Video & Photo</ThemedText>
                  </TouchableOpacity>
                </ThemedView>
              ) : (
                <ThemedView 
                  style={[
                    styles.selectedFileContainer,
                    { borderColor: Colors[colorScheme ?? 'dark'].icon }
                  ]}
                >
                  <IconSymbol name="video.fill" size={24} color={Colors[colorScheme ?? 'dark'].tint} />
                  <ThemedView style={styles.fileInfo}>
                    <ThemedText style={styles.fileName}>
                      {selectedFile.assets[0].name || 'Video File'}
                    </ThemedText>
                    {selectedFile.assets[0].size && (
                      <ThemedText style={styles.fileSize}>
                        {formatFileSize(selectedFile.assets[0].size)}
                      </ThemedText>
                    )}
                  </ThemedView>
                  <TouchableOpacity onPress={clearInput} style={styles.clearButton}>
                    <IconSymbol name="xmark.circle.fill" size={24} color={Colors[colorScheme ?? 'dark'].icon} />
                  </TouchableOpacity>
                </ThemedView>
              )}
              
              {isUploading && (
                <ThemedView style={styles.progressContainer}>
                  <ThemedText style={styles.progressText}>
                    Uploading... {Math.round(uploadProgress)}%
                  </ThemedText>
                  <View style={styles.progressBar}>
                    <View 
                      style={[
                        styles.progressBarFill,
                        { 
                          width: `${uploadProgress}%`,
                          backgroundColor: Colors[colorScheme ?? 'dark'].tint
                        }
                      ]} 
                    />
                  </View>
                </ThemedView>
              )}
            </>
          ) : (
            <ThemedView 
              style={[
                styles.inputContainer,
                { borderColor: Colors[colorScheme ?? 'dark'].icon }
              ]}
            >
              <TextInput
                style={[
                  styles.input,
                  { color: Colors[colorScheme ?? 'dark'].text }
                ]}
                placeholder="Paste your video link here..."
                placeholderTextColor={Colors[colorScheme ?? 'dark'].icon}
                value={link}
                onChangeText={setLink}
                autoCapitalize="none"
                autoCorrect={false}
                multiline
              />
              {link.length > 0 && (
                <TouchableOpacity onPress={clearInput} style={styles.clearButton}>
                  <IconSymbol name="xmark.circle.fill" size={24} color={Colors[colorScheme ?? 'dark'].icon} />
                </TouchableOpacity>
              )}
            </ThemedView>
          )}

          <TouchableOpacity
            style={[
              styles.processButton,
              { backgroundColor: Colors[colorScheme ?? 'dark'].tint },
              (isProcessing || (mode === 'file' && (!selectedFile || selectedFile.canceled))) && styles.processButtonDisabled
            ]}
            onPress={mode === 'file' ? processFile : processLink}
            disabled={isProcessing || (mode === 'file' && (!selectedFile || selectedFile.canceled))}
          >
            {isProcessing ? (
              <>
                <ActivityIndicator color="#1a1a1a" />
                <ThemedText style={styles.processButtonText} lightColor="#000" darkColor="#1a1a1a">
                  {isUploading 
                    ? `Uploading... ${Math.round(uploadProgress)}%`
                    : processingStatus || 'Processing...'}
                </ThemedText>
              </>
            ) : (
              <>
                <IconSymbol name="sparkles" size={20} color="#1a1a1a" />
                <ThemedText style={styles.processButtonText} lightColor="#000" darkColor="#1a1a1a">
                  {mode === 'file' ? 'Upload & Process' : 'Process Link'}
                </ThemedText>
              </>
            )}
          </TouchableOpacity>
        </ThemedView>

        {result && (
          <ThemedView style={styles.resultSection}>
            <ThemedView 
              style={[
                styles.resultCard,
                { borderColor: Colors[colorScheme ?? 'dark'].icon }
              ]}
            >
              <ThemedView style={styles.resultHeader}>
                <ThemedText type="subtitle" style={styles.resultTitle}>
                  {result.title}
                </ThemedText>
                {result.orientation && (
                  <ThemedView style={styles.metadataBadges}>
                    <ThemedView style={styles.badge}>
                      <ThemedText style={styles.badgeText}>
                        {result.orientation === 'vertical' ? '📱 Vertical' : '🖥️ Horizontal'}
                      </ThemedText>
                    </ThemedView>
                    {result.isScreenRecording && (
                      <ThemedView style={styles.badge}>
                        <ThemedText style={styles.badgeText}>📹 Screen Recording</ThemedText>
                      </ThemedView>
                    )}
                  </ThemedView>
                )}
              </ThemedView>
              
              <ThemedView style={styles.resultDivider} />
              
              <ThemedText type="defaultSemiBold" style={styles.sectionLabel}>
                Summary
              </ThemedText>
              <ThemedText style={styles.summary}>
                {result.summary}
              </ThemedText>
              
              <ThemedView style={styles.resultDivider} />
              
              {result.tags && result.tags.length > 0 && (
                <>
                  <ThemedText type="defaultSemiBold" style={styles.sectionLabel}>
                    Tags
                  </ThemedText>
                  <TagList tags={result.tags} />
                  <ThemedView style={styles.resultDivider} />
                </>
              )}
              
              <ThemedText type="defaultSemiBold" style={styles.sectionLabel}>
                Key Points
              </ThemedText>
              {result.keyPoints.map((point, index) => (
                <ThemedView key={index} style={styles.keyPointItem}>
                  <IconSymbol 
                    name="checkmark.circle.fill" 
                    size={20} 
                    color={Colors[colorScheme ?? 'dark'].tint}
                  />
                  <ThemedText style={styles.keyPointText}>{point}</ThemedText>
                </ThemedView>
              ))}
            </ThemedView>
          </ThemedView>
        )}

        <ThemedView style={styles.infoSection}>
          <IconSymbol 
            name="info.circle" 
            size={16} 
            color={Colors[colorScheme ?? 'dark'].icon}
          />
          <ThemedText style={styles.infoText}>
            {mode === 'file' 
              ? 'Upload videos (MP4, MOV) or images (JPG, PNG) up to 100MB'
              : 'Supported: YouTube, Instagram Reels, TikTok, Twitter, and more'}
          </ThemedText>
        </ThemedView>
      </ScrollView>
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  scrollView: {
    flex: 1,
  },
  scrollContent: {
    padding: 20,
  },
  header: {
    alignItems: 'center',
    marginTop: 40,
    marginBottom: 30,
  },
  title: {
    marginTop: 16,
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 16,
    opacity: 0.7,
    textAlign: 'center',
  },
  modeToggle: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 24,
  },
  modeButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 12,
    borderRadius: 12,
    borderWidth: 2,
    gap: 8,
  },
  modeButtonActive: {
    borderColor: '#6C63FF',
  },
  modeButtonText: {
    fontSize: 14,
    fontWeight: '600',
  },
  inputSection: {
    marginBottom: 24,
  },
  inputContainer: {
    borderWidth: 2,
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
    minHeight: 100,
    position: 'relative',
  },
  input: {
    fontSize: 16,
    lineHeight: 24,
    minHeight: 60,
  },
  filePickerContainer: {
    flexDirection: 'row',
    gap: 12,
    marginBottom: 16,
  },
  filePickerButton: {
    flex: 1,
    borderWidth: 2,
    borderRadius: 16,
    padding: 24,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  filePickerText: {
    fontSize: 14,
    fontWeight: '600',
    textAlign: 'center',
  },
  filePickerSubtext: {
    fontSize: 12,
    opacity: 0.7,
    textAlign: 'center',
    marginTop: 4,
  },
  selectedFileContainer: {
    borderWidth: 2,
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    position: 'relative',
  },
  fileInfo: {
    flex: 1,
  },
  fileName: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 4,
  },
  fileSize: {
    fontSize: 12,
    opacity: 0.7,
  },
  progressContainer: {
    marginBottom: 16,
  },
  progressText: {
    fontSize: 14,
    marginBottom: 8,
    textAlign: 'center',
  },
  progressBar: {
    height: 8,
    borderRadius: 4,
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
    overflow: 'hidden',
  },
  progressBarFill: {
    height: '100%',
    borderRadius: 4,
  },
  clearButton: {
    position: 'absolute',
    top: 12,
    right: 12,
  },
  processButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 18,
    borderRadius: 16,
    gap: 8,
  },
  processButtonDisabled: {
    opacity: 0.6,
  },
  processButtonText: {
    fontSize: 18,
    fontWeight: '700',
  },
  resultSection: {
    marginBottom: 24,
  },
  resultCard: {
    borderWidth: 2,
    borderRadius: 16,
    padding: 20,
  },
  resultHeader: {
    marginBottom: 16,
  },
  resultTitle: {
    marginBottom: 12,
  },
  metadataBadges: {
    flexDirection: 'row',
    gap: 8,
    flexWrap: 'wrap',
  },
  badge: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 12,
    backgroundColor: 'rgba(108, 99, 255, 0.2)',
  },
  badgeText: {
    fontSize: 12,
    fontWeight: '600',
  },
  resultDivider: {
    height: 1,
    backgroundColor: '#E91E63',
    marginVertical: 16,
    opacity: 0.3,
  },
  sectionLabel: {
    marginBottom: 8,
    fontSize: 16,
  },
  summary: {
    lineHeight: 24,
    opacity: 0.9,
  },
  keyPointItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
    marginBottom: 12,
  },
  keyPointText: {
    flex: 1,
    lineHeight: 22,
  },
  infoSection: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    marginTop: 8,
  },
  infoText: {
    fontSize: 13,
    opacity: 0.6,
  },
});
