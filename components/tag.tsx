import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { useColorScheme } from '@/hooks/use-color-scheme';

interface TagProps {
  tag: string;
  index?: number;
}

// Color palette for tags - different colors for visual distinction
const TAG_COLORS = [
  { bg: '#E3F2FD', text: '#1976D2' }, // Blue
  { bg: '#F3E5F5', text: '#7B1FA2' }, // Purple
  { bg: '#E8F5E9', text: '#388E3C' }, // Green
  { bg: '#FFF3E0', text: '#F57C00' }, // Orange
  { bg: '#FCE4EC', text: '#C2185B' }, // Pink
  { bg: '#E0F2F1', text: '#00796B' }, // Teal
  { bg: '#FFF9C4', text: '#F9A825' }, // Yellow
  { bg: '#E1BEE7', text: '#6A1B9A' }, // Deep Purple
  { bg: '#BBDEFB', text: '#1565C0' }, // Light Blue
  { bg: '#C8E6C9', text: '#2E7D32' }, // Light Green
];

// Dark mode colors
const TAG_COLORS_DARK = [
  { bg: '#1E3A5F', text: '#90CAF9' }, // Blue
  { bg: '#4A148C', text: '#CE93D8' }, // Purple
  { bg: '#1B5E20', text: '#A5D6A7' }, // Green
  { bg: '#E65100', text: '#FFB74D' }, // Orange
  { bg: '#880E4F', text: '#F48FB1' }, // Pink
  { bg: '#004D40', text: '#80CBC4' }, // Teal
  { bg: '#F57F17', text: '#FFF59D' }, // Yellow
  { bg: '#4A148C', text: '#BA68C8' }, // Deep Purple
  { bg: '#0D47A1', text: '#64B5F6' }, // Light Blue
  { bg: '#1B5E20', text: '#81C784' }, // Light Green
];

export function Tag({ tag, index = 0 }: TagProps) {
  const colorScheme = useColorScheme();
  const colors = colorScheme === 'dark' ? TAG_COLORS_DARK : TAG_COLORS;
  const colorIndex = index % colors.length;
  const color = colors[colorIndex];

  return (
    <View style={[styles.tag, { backgroundColor: color.bg }]}>
      <Text style={[styles.tagText, { color: color.text }]}>
        {tag}
      </Text>
    </View>
  );
}

interface TagListProps {
  tags: string[];
}

export function TagList({ tags }: TagListProps) {
  if (!tags || tags.length === 0) {
    return null;
  }

  return (
    <View style={styles.tagList}>
      {tags.map((tag, index) => (
        <Tag key={`${tag}-${index}`} tag={tag} index={index} />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  tag: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    marginRight: 8,
    marginBottom: 8,
  },
  tagText: {
    fontSize: 12,
    fontWeight: '600',
  },
  tagList: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginTop: 8,
  },
});

