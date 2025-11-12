import { useState, useEffect } from 'react';
import { StyleSheet, TouchableOpacity, FlatList, TextInput, Alert, Image, Dimensions, View, RefreshControl, Linking } from 'react-native';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { IconSymbol } from '@/components/ui/icon-symbol';
import { useColorScheme } from '@/hooks/use-color-scheme';
import { Colors } from '@/constants/theme';
import { useVideos } from '@/contexts/VideoContext';
import { Video } from '@/types/video';
import { APIService } from '@/services/api';
import { TagList } from '@/components/tag';
import { RecipeCard } from '@/components/recipe-card';

export default function VideoMemoryScreen() {
  const colorScheme = useColorScheme();
  const { videos, deleteVideo, loadVideosFromDynamoDB } = useVideos();
  const [searchQuery, setSearchQuery] = useState('');
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [thumbnailIndices, setThumbnailIndices] = useState<Record<string, number>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  // Load videos from DynamoDB when component mounts
  useEffect(() => {
    loadVideos();
  }, []);

  const loadVideos = async () => {
    try {
      setIsLoading(true);
      await loadVideosFromDynamoDB();
    } catch (error) {
      console.error('Failed to load videos from DynamoDB:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const onRefresh = async () => {
    setRefreshing(true);
    try {
      await loadVideosFromDynamoDB();
    } catch (error) {
      console.error('Failed to refresh videos:', error);
    } finally {
      setRefreshing(false);
    }
  };

  const filteredVideos = videos.filter(video => {
    const query = searchQuery.toLowerCase();
    return (
      video.title.toLowerCase().includes(query) ||
      video.summary.toLowerCase().includes(query) ||
      video.keyPoints.some(point => point.toLowerCase().includes(query)) ||
      (video.tags && video.tags.some(tag => tag.toLowerCase().includes(query)))
    );
  });

  const toggleExpand = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const handleDelete = (id: string, title: string) => {
    Alert.alert(
      'Delete Video',
      `Are you sure you want to delete "${title}"?`,
      [
        { text: 'Cancel', style: 'cancel' },
        { 
          text: 'Delete', 
          style: 'destructive',
          onPress: () => deleteVideo(id)
        }
      ]
    );
  };

  const getPlatformIcon = (platform: string) => {
    switch (platform.toLowerCase()) {
      case 'youtube':
        return 'play.rectangle.fill';
      case 'instagram':
        return 'camera.fill';
      case 'tiktok':
        return 'music.note';
      default:
        return 'video.fill';
    }
  };

  const renderVideoCard = ({ item }: { item: Video }) => {
    // Safety check - ensure item exists and has required fields
    if (!item || !item.id) {
      return null;
    }

    const isExpanded = expandedId === item.id;
    const currentThumbnailIndex = thumbnailIndices[item.id] || 0;
    
    // Ensure arrays are valid
    const tags = Array.isArray(item.tags) ? item.tags : [];
    const products = Array.isArray(item.products) ? item.products.filter(p => p && typeof p === 'object' && p.name && p.url) : [];
    const thumbnails = Array.isArray(item.thumbnails) ? item.thumbnails : [];
    
    // Debug logging
    if (thumbnails.length > 0) {
      console.log(`[Video ${item.id}] Thumbnails count: ${thumbnails.length}`, thumbnails.map((_, i) => i));
    }
    
    // Debug logging for products
    if (products.length > 0) {
      console.log(`[Video ${item.id}] Products:`, products);
    }

    return (
        <ThemedView
          style={[
            styles.videoCard,
            { borderColor: Colors[colorScheme ?? 'dark'].icon }
          ]}
        >
          <ThemedView style={styles.cardHeader}>
            <ThemedView style={styles.platformBadge}>
              <IconSymbol
                name={getPlatformIcon(item.platform)}
                size={16}
                color={Colors[colorScheme ?? 'dark'].tint}
              />
              <ThemedText style={styles.platformText}>{item.platform}</ThemedText>
            </ThemedView>
            <ThemedView style={styles.headerRight}>
              <ThemedText style={styles.dateText}>{item.savedAt}</ThemedText>
              <TouchableOpacity 
                onPress={(e) => {
                  e.stopPropagation();
                  handleDelete(item.id, item.title);
                }}
                style={styles.deleteButton}
              >
                <IconSymbol
                  name="trash"
                  size={18}
                  color="#FF69B4"
                />
              </TouchableOpacity>
            </ThemedView>
          </ThemedView>

          <ThemedText type="subtitle" style={styles.videoTitle}>
            {item.title}
          </ThemedText>

          {/* Display tags */}
          {tags.length > 0 && (
            <TagList tags={tags} />
          )}

          {/* Display product links */}
          {products.length > 0 && (
            <ThemedView style={styles.productsContainer}>
              <ThemedText type="defaultSemiBold" style={styles.productsLabel}>
                Products & Links
              </ThemedText>
              {products.map((product, index) => (
                <TouchableOpacity
                  key={index}
                  style={styles.productItem}
                  onPress={() => {
                    // Open product URL in browser
                    Linking.openURL(product.url).catch(err => console.error('Failed to open URL:', err));
                  }}
                >
                  <IconSymbol
                    name="link.circle.fill"
                    size={18}
                    color={Colors[colorScheme ?? 'dark'].tint}
                  />
                  <ThemedView style={styles.productInfo}>
                    <ThemedText type="defaultSemiBold" style={styles.productName}>
                      {product.name}
                    </ThemedText>
                    {product.description && (
                      <ThemedText style={styles.productDescription} numberOfLines={1}>
                        {product.description}
                      </ThemedText>
                    )}
                    <ThemedText style={styles.productUrl} numberOfLines={1}>
                      {product.url}
                    </ThemedText>
                  </ThemedView>
                  <IconSymbol
                    name="arrow.up.right.square"
                    size={18}
                    color={Colors[colorScheme ?? 'dark'].icon}
                  />
                </TouchableOpacity>
              ))}
            </ThemedView>
          )}

          {/* Display Recipe Card if video has a recipe */}
          {item.recipe && 
           typeof item.recipe === 'object' && 
           item.recipe.recipeName && 
           (Array.isArray(item.recipe.ingredients) || Array.isArray(item.recipe.instructions)) && (
            <View style={styles.recipeSection}>
              <RecipeCard recipe={item.recipe} />
            </View>
          )}

          {/* Display AI-selected key frame thumbnails - Instagram style swipeable */}
          {thumbnails.length > 0 && (
            <View style={styles.thumbnailsContainer}>
              <FlatList
                data={thumbnails}
                horizontal
                pagingEnabled
                showsHorizontalScrollIndicator={false}
                snapToInterval={Dimensions.get('window').width - 40}
                snapToAlignment="start"
                decelerationRate="fast"
                scrollEnabled={true}
                nestedScrollEnabled={true}
                keyExtractor={(_, index) => `thumbnail-${item.id}-${index}`}
                renderItem={({ item: thumbnail, index }) => {
                  const thumbnailWidth = Dimensions.get('window').width - 40;
                  return (
                    <Image
                      source={{ uri: thumbnail }}
                      style={[styles.thumbnail, { width: thumbnailWidth }]}
                      resizeMode="cover"
                    />
                  );
                }}
                getItemLayout={(data, index) => ({
                  length: Dimensions.get('window').width - 40,
                  offset: (Dimensions.get('window').width - 40) * index,
                  index,
                })}
                contentContainerStyle={styles.thumbnailsContent}
                onMomentumScrollEnd={(event) => {
                  const thumbnailWidth = Dimensions.get('window').width - 40;
                  const index = Math.round(
                    event.nativeEvent.contentOffset.x / thumbnailWidth
                  );
                  const clampedIndex = Math.max(0, Math.min(index, thumbnails.length - 1));
                  setThumbnailIndices(prev => ({
                    ...prev,
                    [item.id]: clampedIndex
                  }));
                }}
              />
              {/* Dots indicator - Always show if we have thumbnails */}
              {thumbnails.length > 0 && (
                <View style={styles.dotsContainer}>
                  {thumbnails.map((_, idx) => (
                    <View
                      key={idx}
                      style={[
                        styles.dot,
                        idx === currentThumbnailIndex && styles.dotActive
                      ]}
                    />
                  ))}
                </View>
              )}
            </View>
          )}

          <ThemedText style={styles.videoSummary} numberOfLines={isExpanded ? undefined : 2}>
            {item.summary}
          </ThemedText>

          {isExpanded && (
            <>
              <ThemedView style={styles.divider} />
              <ThemedText type="defaultSemiBold" style={styles.keyPointsLabel}>
                Key Points
              </ThemedText>
              {item.keyPoints.map((point, index) => (
                <ThemedView key={index} style={styles.keyPointItem}>
                  <IconSymbol
                    name="checkmark.circle.fill"
                    size={18}
                    color={Colors[colorScheme ?? 'dark'].tint}
                  />
                  <ThemedText style={styles.keyPointText}>{point}</ThemedText>
                </ThemedView>
              ))}
            </>
          )}

          <TouchableOpacity 
            style={styles.expandIndicator}
            onPress={() => toggleExpand(item.id)}
            activeOpacity={0.7}
          >
            <IconSymbol
              name={isExpanded ? 'chevron.up' : 'chevron.down'}
              size={20}
              color={Colors[colorScheme ?? 'dark'].icon}
            />
          </TouchableOpacity>
        </ThemedView>
    );
  };

  return (
    <ThemedView style={styles.container}>
      <ThemedView style={styles.header}>
        <ThemedView style={styles.titleSection}>
          <IconSymbol
            name="brain"
            size={40}
            color={Colors[colorScheme ?? 'dark'].tint}
          />
          <ThemedView>
            <ThemedText type="title" style={styles.headerTitle}>
              Project R
            </ThemedText>
            <ThemedText style={styles.headerSubtitle}>
              {videos.length} videos saved
            </ThemedText>
          </ThemedView>
        </ThemedView>

        <ThemedView
          style={[
            styles.searchContainer,
            { borderColor: Colors[colorScheme ?? 'dark'].icon }
          ]}
        >
          <IconSymbol
            name="magnifyingglass"
            size={20}
            color={Colors[colorScheme ?? 'dark'].icon}
          />
          <TextInput
            style={[
              styles.searchInput,
              { color: Colors[colorScheme ?? 'dark'].text }
            ]}
            placeholder="Search your videos..."
            placeholderTextColor={Colors[colorScheme ?? 'dark'].icon}
            value={searchQuery}
            onChangeText={setSearchQuery}
          />
          {searchQuery.length > 0 && (
            <TouchableOpacity onPress={() => setSearchQuery('')}>
              <IconSymbol
                name="xmark.circle.fill"
                size={20}
                color={Colors[colorScheme ?? 'dark'].icon}
              />
            </TouchableOpacity>
          )}
        </ThemedView>
      </ThemedView>

      {filteredVideos.length === 0 ? (
        <ThemedView style={styles.emptyState}>
          <IconSymbol
            name="sparkles"
            size={60}
            color={Colors[colorScheme ?? 'dark'].icon}
          />
          <ThemedText type="subtitle" style={styles.emptyTitle}>
            {searchQuery ? 'No videos found' : 'No videos yet'}
          </ThemedText>
          <ThemedText style={styles.emptyText}>
            {searchQuery
              ? 'Try adjusting your search query'
              : 'Start saving videos from the Home tab'}
          </ThemedText>
        </ThemedView>
      ) : (
        <FlatList
          data={filteredVideos}
          renderItem={renderVideoCard}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.listContent}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={onRefresh}
              tintColor={Colors[colorScheme ?? 'dark'].tint}
            />
          }
        />
      )}
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  header: {
    padding: 20,
    paddingTop: 60,
  },
  titleSection: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 16,
    marginBottom: 20,
  },
  headerTitle: {
    marginBottom: 4,
  },
  headerSubtitle: {
    fontSize: 14,
    opacity: 0.6,
  },
  searchContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    borderWidth: 2,
    borderRadius: 12,
    padding: 12,
  },
  searchInput: {
    flex: 1,
    fontSize: 16,
  },
  listContent: {
    padding: 20,
    paddingTop: 0,
  },
  videoCard: {
    borderWidth: 2,
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  platformBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  headerRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  platformText: {
    fontSize: 13,
    fontWeight: '600',
    opacity: 0.8,
  },
  dateText: {
    fontSize: 12,
    opacity: 0.5,
  },
  deleteButton: {
    padding: 4,
  },
  videoTitle: {
    marginBottom: 8,
    fontSize: 18,
  },
  thumbnailsContainer: {
    marginTop: 8,
    marginBottom: 8,
    position: 'relative',
  },
  thumbnailsContent: {
    paddingHorizontal: 0,
  },
  thumbnail: {
    height: 200,
    borderRadius: 12,
    backgroundColor: '#f0f0f0',
    marginRight: 0, // No margin between items for seamless swipe
  },
  dotsContainer: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 6,
    marginTop: 8,
    position: 'absolute',
    bottom: 8,
    left: 0,
    right: 0,
  },
  dot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: 'rgba(255, 255, 255, 0.4)',
  },
  dotActive: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: 'rgba(255, 255, 255, 0.9)',
  },
  videoSummary: {
    lineHeight: 22,
    opacity: 0.8,
    marginBottom: 8,
  },
  productsContainer: {
    marginTop: 12,
    marginBottom: 12,
  },
  recipeSection: {
    marginTop: 12,
    marginBottom: 12,
  },
  productsLabel: {
    marginBottom: 8,
    fontSize: 14,
  },
  productItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 12,
    borderRadius: 8,
    backgroundColor: 'rgba(128, 128, 128, 0.1)',
    marginBottom: 8,
  },
  productInfo: {
    flex: 1,
    gap: 4,
  },
  productName: {
    fontSize: 14,
  },
  productDescription: {
    fontSize: 12,
    opacity: 0.7,
  },
  productUrl: {
    fontSize: 11,
    opacity: 0.5,
    fontFamily: 'monospace',
  },
  divider: {
    height: 1,
    backgroundColor: '#E91E63',
    marginVertical: 12,
    opacity: 0.3,
  },
  keyPointsLabel: {
    marginBottom: 8,
    fontSize: 15,
  },
  keyPointItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
    marginBottom: 8,
  },
  keyPointText: {
    flex: 1,
    lineHeight: 20,
    fontSize: 14,
  },
  expandIndicator: {
    alignItems: 'center',
    marginTop: 8,
    padding: 8,
  },
  emptyState: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 40,
  },
  emptyTitle: {
    marginTop: 20,
    marginBottom: 8,
  },
  emptyText: {
    textAlign: 'center',
    opacity: 0.6,
  },
});
